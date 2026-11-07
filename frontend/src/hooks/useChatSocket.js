import { useCallback, useEffect, useRef, useState } from 'react'
import { chatApi } from '../api'
import { wsUrl } from '../config'

const PING_EVERY_MS = 25000

/*
  WebSocket одной переписки (см. docs/CHAT.md).

  const { status, send } = useChatSocket(conversationId, (event) => { ... })

  - Подключается по одноразовому билету (токен не попадает в адрес).
  - Раз в 25 секунд шлёт ping, чтобы собеседник видел нас online.
  - Если связь оборвалась — переподключается (1, 2, 4 ... до 15 секунд).
  status: 'connecting' | 'open' | 'closed'
*/
export function useChatSocket(conversationId, onEvent) {
  const [status, setStatus] = useState('connecting')
  const socketRef = useRef(null)
  const handlerRef = useRef(onEvent)

  useEffect(() => {
    handlerRef.current = onEvent
  })

  useEffect(() => {
    if (!conversationId) return undefined

    let stopped = false
    let attempt = 0
    let pingTimer = null
    let reconnectTimer = null

    function scheduleReconnect() {
      attempt += 1
      reconnectTimer = setTimeout(connect, Math.min(1000 * 2 ** (attempt - 1), 15000))
    }

    async function connect() {
      if (stopped) return
      setStatus('connecting')

      let ticket
      try {
        ticket = (await chatApi.ticket()).ticket
      } catch {
        if (!stopped) {
          setStatus('closed')
          scheduleReconnect()
        }
        return
      }
      if (stopped) return

      const socket = new WebSocket(wsUrl(`/ws/chat/${conversationId}/?ticket=${ticket}`))
      socketRef.current = socket

      socket.onopen = () => {
        attempt = 0
        setStatus('open')
        pingTimer = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'ping' }))
        }, PING_EVERY_MS)
      }

      socket.onmessage = (message) => {
        try {
          handlerRef.current?.(JSON.parse(message.data))
        } catch {
          // Битое сообщение просто пропускаем
        }
      }

      socket.onclose = () => {
        clearInterval(pingTimer)
        if (socketRef.current === socket) socketRef.current = null
        if (!stopped) {
          setStatus('closed')
          scheduleReconnect()
        }
      }
    }

    connect()

    return () => {
      stopped = true
      clearTimeout(reconnectTimer)
      clearInterval(pingTimer)
      socketRef.current?.close()
      socketRef.current = null
    }
  }, [conversationId])

  const send = useCallback((data) => {
    const socket = socketRef.current
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(data))
      return true
    }
    return false
  }, [])

  return { status, send }
}

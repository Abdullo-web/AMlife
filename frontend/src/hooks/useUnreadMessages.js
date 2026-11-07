import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { chatApi } from '../api'
import { useAuth } from '../context/AuthContext'

/*
  Число непрочитанных сообщений для значка в шапке.
  Отдельного WebSocket для "входящих" в backend нет, поэтому
  обновляем при смене страницы и раз в 30 секунд.
*/
export function useUnreadMessages() {
  const { isAuthenticated } = useAuth()
  const location = useLocation()
  const [count, setCount] = useState(0)

  useEffect(() => {
    if (!isAuthenticated) {
      setCount(0)
      return undefined
    }

    const load = () =>
      chatApi
        .conversations({ page_size: 50 })
        .then((page) => setCount(page.results.reduce((sum, item) => sum + item.unread_count, 0)))
        .catch(() => {})

    load()
    const timer = setInterval(load, 30000)
    return () => clearInterval(timer)
  }, [isAuthenticated, location.pathname])

  return count
}

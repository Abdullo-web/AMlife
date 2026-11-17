import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Ban, Check, CheckCheck, Clock, ImagePlus, Mic, SendHorizontal, X } from 'lucide-react'
import Avatar from '../ui/Avatar'
import Button from '../ui/Button'
import { ErrorState, PageLoader } from '../ui/Feedback'
import { chatApi, moderationApi, profilesApi } from '../../api'
import ConfirmButton from '../ui/ConfirmButton'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useChatSocket } from '../../hooks/useChatSocket'
import { useVoiceRecorder } from '../../hooks/useVoiceRecorder'
import { ALLOWED_IMAGE_TYPES, MAX_IMAGE_MB } from '../../config'
import { otherParticipant } from './ConversationList'
import { dayLabel, formatTime, isSameDay, timeAgo } from '../../utils/format'
import { errorMessage } from '../../utils/errors'

const PAGE_SIZE = 50
const TYPING_SEND_EVERY = 2000
const TYPING_IDLE = 3000
const TYPING_HIDE_AFTER = 6000

function newClientId() {
  return window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

// Добавляет сообщения без повторов (по id или client_id) и сортирует по времени
function mergeMessages(current, incoming) {
  const result = [...current]
  incoming.forEach((message) => {
    const index = result.findIndex(
      (item) => (message.id && item.id === message.id) || (message.client_id && item.client_id === message.client_id)
    )
    if (index === -1) result.push(message)
    else result[index] = { ...result[index], ...message, pending: false, failed: false }
  })
  return result.sort((a, b) => new Date(a.created_at) - new Date(b.created_at))
}

// Сообщения: сначала последняя страница (самые свежие), раньше — по кнопке
function useMessages(conversationId) {
  const [messages, setMessages] = useState([])
  const [olderPage, setOlderPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const loadLatest = useCallback(async () => {
    const first = await chatApi.messages(conversationId, { page_size: PAGE_SIZE })
    const lastPage = Math.max(1, Math.ceil(first.count / PAGE_SIZE))
    const latest = lastPage > 1 ? await chatApi.messages(conversationId, { page_size: PAGE_SIZE, page: lastPage }) : first
    setMessages((current) => mergeMessages(current, latest.results))
    return lastPage - 1
  }, [conversationId])

  useEffect(() => {
    setMessages([])
    setLoading(true)
    setError(null)
    loadLatest()
      .then(setOlderPage)
      .catch(setError)
      .finally(() => setLoading(false))
  }, [loadLatest])

  async function loadOlder() {
    if (olderPage < 1) return
    const page = await chatApi.messages(conversationId, { page_size: PAGE_SIZE, page: olderPage })
    setMessages((current) => mergeMessages(current, page.results))
    setOlderPage(olderPage - 1)
  }

  return { messages, setMessages, loading, error, loadLatest, loadOlder, hasOlder: olderPage > 0 }
}

function statusText(person, typing) {
  if (typing) return 'печатает…'
  if (person?.is_online) return 'в сети'
  if (person?.last_seen) return `был(а) ${timeAgo(person.last_seen)}`
  return 'не в сети'
}

function MessageStatus({ message }) {
  if (message.failed) return <AlertCircle size={14} aria-label="Не отправлено" />
  if (message.pending) return <Clock size={13} aria-label="Отправляется" />
  if (message.is_read) return <CheckCheck size={15} aria-label="Прочитано" />
  return <Check size={15} aria-label="Доставлено" />
}

export default function ChatThread({ conversationId, onActivity }) {
  const { user } = useAuth()
  const toast = useToast()
  const [conversation, setConversation] = useState(null)
  const [conversationError, setConversationError] = useState(null)
  const [other, setOther] = useState(null)
  const [otherProfileId, setOtherProfileId] = useState(null)
  const [typing, setTyping] = useState(false)
  const [text, setText] = useState('')
  const recorder = useVoiceRecorder()
  const fileInput = useRef(null)

  const { messages, setMessages, loading, error, loadLatest, loadOlder, hasOlder } = useMessages(conversationId)

  const listRef = useRef(null)
  const stickToBottom = useRef(true)
  const typingTimers = useRef({ lastSent: 0, idle: null, hide: null })
  // Функция отправки по WebSocket (появляется ниже, после useChatSocket)
  const sendRef = useRef(() => false)

  // Переписка и собеседник
  useEffect(() => {
    setConversation(null)
    setConversationError(null)
    chatApi
      .conversation(conversationId)
      .then((data) => {
        setConversation(data)
        const person = otherParticipant(data, user.id)
        setOther(person)
        profilesApi.byUser(person.id).then((profile) => setOtherProfileId(profile?.id)).catch(() => {})
      })
      .catch(setConversationError)
  }, [conversationId, user.id])

  const markRead = useCallback(
    (send) => {
      if (document.visibilityState !== 'visible') return
      if (!send({ type: 'read' })) chatApi.read(conversationId).catch(() => {})
    },
    [conversationId]
  )

  const handleEvent = useCallback(
    (event) => {
      switch (event.type) {
        case 'message': {
          setMessages((current) => mergeMessages(current, [event]))
          if (event.sender_id !== user.id) {
            setTyping(false)
            markRead(sendRef.current)
          }
          onActivity?.()
          break
        }
        case 'read_receipt':
          if (event.reader_id !== user.id) {
            setMessages((current) => current.map((m) => (m.sender_id === user.id ? { ...m, is_read: true } : m)))
          }
          break
        case 'typing':
          setTyping(true)
          clearTimeout(typingTimers.current.hide)
          typingTimers.current.hide = setTimeout(() => setTyping(false), TYPING_HIDE_AFTER)
          break
        case 'typing_stopped':
          setTyping(false)
          break
        case 'presence':
          setOther((person) =>
            person && person.id === event.user_id
              ? { ...person, is_online: event.is_online, last_seen: event.last_seen || person.last_seen }
              : person
          )
          break
        case 'error':
          toast.error(event.error)
          break
        default:
          break
      }
    },
    [user.id, markRead, onActivity, toast, setMessages]
  )

  const socket = useChatSocket(conversationId, handleEvent)
  sendRef.current = socket.send

  // После (пере)подключения догружаем то, что могли пропустить, и отмечаем прочитанным
  useEffect(() => {
    if (socket.status === 'open') {
      loadLatest().catch(() => {})
      markRead(socket.send)
    }
  }, [socket.status, socket.send, loadLatest, markRead])

  // Прокрутка вниз при новых сообщениях (если пользователь и так был внизу)
  useLayoutEffect(() => {
    const list = listRef.current
    if (list && stickToBottom.current) list.scrollTop = list.scrollHeight
  }, [messages, typing])

  function onScroll() {
    const list = listRef.current
    stickToBottom.current = list.scrollHeight - list.scrollTop - list.clientHeight < 80
  }

  function stopTyping() {
    const timers = typingTimers.current
    clearTimeout(timers.idle)
    if (timers.lastSent) {
      socket.send({ type: 'typing_stopped' })
      timers.lastSent = 0
    }
  }

  function onTextChange(event) {
    setText(event.target.value)
    const timers = typingTimers.current
    const now = Date.now()

    if (!event.target.value.trim()) {
      stopTyping()
      return
    }
    if (now - timers.lastSent > TYPING_SEND_EVERY) {
      socket.send({ type: 'typing' })
      timers.lastSent = now
    }
    clearTimeout(timers.idle)
    timers.idle = setTimeout(stopTyping, TYPING_IDLE)
  }

  async function deliver(message) {
    // Сначала WebSocket; если он не подключён — REST. client_id не даст сохранить дважды.
    if (socket.send({ type: 'message', text: message.text, client_id: message.client_id })) return

    try {
      const saved = await chatApi.send(conversationId, message.text, message.client_id)
      setMessages((current) => mergeMessages(current, [saved]))
    } catch (err) {
      setMessages((current) =>
        current.map((item) => (item.client_id === message.client_id ? { ...item, pending: false, failed: true } : item))
      )
      toast.error(errorMessage(err))
    }
  }

  function send(event) {
    event?.preventDefault()
    const value = text.trim()
    if (!value) return

    const message = {
      client_id: newClientId(),
      text: value,
      sender_id: user.id,
      sender: user.username,
      created_at: new Date().toISOString(),
      is_read: false,
      pending: true,
    }
    stickToBottom.current = true
    setMessages((current) => [...current, message])
    setText('')
    stopTyping()
    deliver(message)
    onActivity?.()
  }

  // Фото или голосовое: сразу показываем у себя, потом загружаем
  async function deliverFile(message) {
    try {
      const saved = await chatApi.upload(conversationId, message.kind, message.file, {
        text: message.text,
        duration: message.duration,
        clientId: message.client_id,
      })
      setMessages((current) => mergeMessages(current, [saved]))
    } catch (err) {
      setMessages((current) =>
        current.map((item) => (item.client_id === message.client_id ? { ...item, pending: false, failed: true } : item))
      )
      toast.error(errorMessage(err))
    }
  }

  function sendFile(kind, file, extra = {}) {
    const message = {
      client_id: newClientId(),
      kind,
      file,
      attachment: URL.createObjectURL(file),
      text: '',
      sender_id: user.id,
      sender: user.username,
      created_at: new Date().toISOString(),
      is_read: false,
      pending: true,
      ...extra,
    }
    stickToBottom.current = true
    setMessages((current) => [...current, message])
    deliverFile(message)
    onActivity?.()
  }

  function pickPhoto(event) {
    const file = event.target.files[0]
    event.target.value = ''
    if (!file) return
    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) return toast.error('Подойдут только JPEG, PNG или WEBP.')
    if (file.size > MAX_IMAGE_MB * 1024 * 1024) return toast.error(`Фото больше ${MAX_IMAGE_MB} МБ.`)
    // Подпись — то, что уже написано в поле
    sendFile('image', file, { text: text.trim() })
    setText('')
  }

  async function startVoice() {
    try {
      await recorder.start()
    } catch {
      toast.error('Нет доступа к микрофону. Разрешите его в настройках браузера.')
    }
  }

  async function sendVoice() {
    const result = await recorder.stop()
    if (result && result.duration >= 1) sendFile('voice', result.file, { duration: result.duration })
  }

  function retry(message) {
    setMessages((current) =>
      current.map((item) => (item.client_id === message.client_id ? { ...item, pending: true, failed: false } : item))
    )
    if (message.file) deliverFile(message)
    else deliver(message)
  }

  function onKeyDown(event) {
    // Enter — отправить, Shift+Enter — новая строка
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      send()
    }
  }

  if (conversationError) return <ErrorState error={conversationError} />
  if (!conversation || loading) return <PageLoader />
  if (error) return <ErrorState error={error} />

  const name = other?.full_name || other?.username

  async function setBlocked(block) {
    try {
      if (block) await moderationApi.block(other.id)
      else await moderationApi.unblock(other.id)
      setConversation((current) => ({ ...current, blocked: block || undefined, blocked_by_me: block }))
      // Сервер пересчитает «blocked» с учётом блокировки с другой стороны
      chatApi.conversation(conversationId).then(setConversation).catch(() => {})
      toast.success(block ? 'Пользователь заблокирован' : 'Пользователь разблокирован')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <section className="thread" aria-label={`Переписка с ${name}`}>
      <header className="thread-head">
        <Link to="/messages" className="icon-link thread-back" aria-label="Все переписки">
          <ArrowLeft size={20} />
        </Link>
        <Link to={otherProfileId ? `/users/${otherProfileId}` : '#'} className="thread-person">
          <Avatar src={other?.avatar} name={name} size={42} online={other?.is_online} />
          <span>
            <strong>{name}</strong>
            <small className={typing ? 'is-typing' : ''}>{statusText(other, typing)}</small>
          </span>
        </Link>
        {socket.status !== 'open' && !conversation.blocked && (
          <span className="thread-connection" role="status">
            {socket.status === 'connecting' ? 'Подключение…' : 'Нет связи, переподключаемся'}
          </span>
        )}
        {other && !conversation.blocked_by_me && (
          <ConfirmButton
            size="sm"
            variant="ghost"
            className="thread-block"
            onConfirm={() => setBlocked(true)}
            confirmText="Заблокировать?"
            aria-label="Заблокировать пользователя"
          >
            <Ban size={16} />
          </ConfirmButton>
        )}
      </header>

      <div className="thread-messages" ref={listRef} onScroll={onScroll}>
        {hasOlder && (
          <div className="thread-older">
            <Button size="sm" variant="ghost" onClick={loadOlder}>
              Показать ранние сообщения
            </Button>
          </div>
        )}

        {messages.length === 0 && (
          <div className="thread-empty">
            <Avatar src={other?.avatar} name={name} size={64} />
            <p>Начните разговор с {name}</p>
          </div>
        )}

        {messages.map((message, index) => {
          const previous = messages[index - 1]
          const mine = message.sender_id === user.id
          const newDay = !previous || !isSameDay(previous.created_at, message.created_at)
          const grouped = previous && !newDay && previous.sender_id === message.sender_id

          return (
            <Fragment key={message.id || message.client_id}>
              {newDay && <div className="thread-day">{dayLabel(message.created_at)}</div>}
              <div className={`bubble-row ${mine ? 'is-mine' : ''} ${grouped ? 'is-grouped' : ''}`}>
                <div className={`bubble ${message.failed ? 'is-failed' : ''} ${message.kind === 'image' ? 'is-media' : ''}`}>
                  {message.warning && !mine && (
                    <div className="bubble-warning" role="note">
                      <AlertCircle size={14} /> {message.warning}
                    </div>
                  )}
                  {message.kind === 'image' && message.attachment && (
                    <a href={message.attachment} target="_blank" rel="noopener noreferrer" className="bubble-photo">
                      <img src={message.attachment} alt="Фото" loading="lazy" />
                    </a>
                  )}
                  {message.kind === 'voice' && message.attachment && (
                    <audio className="bubble-voice" controls preload="metadata" src={message.attachment} />
                  )}
                  {message.text && <p>{message.text}</p>}
                  <span className="bubble-meta">
                    {formatTime(message.created_at)}
                    {mine && <MessageStatus message={message} />}
                  </span>
                </div>
                {message.failed && (
                  <button className="bubble-retry" onClick={() => retry(message)}>
                    Повторить
                  </button>
                )}
              </div>
            </Fragment>
          )
        })}

        {typing && (
          <div className="bubble-row">
            <div className="bubble typing-bubble" aria-label={`${name} печатает`}>
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
      </div>

      {conversation.blocked ? (
        <div className="composer composer-blocked" role="status">
          {conversation.blocked_by_me ? (
            <>
              <span>Вы заблокировали этого пользователя — переписка недоступна.</span>
              <Button size="sm" onClick={() => setBlocked(false)}>
                Разблокировать
              </Button>
            </>
          ) : (
            <span>Пользователь ограничил переписку с вами.</span>
          )}
        </div>
      ) : (
      <form className="composer" onSubmit={send}>
        {recorder.recording ? (
          <div className="composer-recording" role="status">
            <button type="button" className="composer-icon" onClick={recorder.cancel} aria-label="Отменить запись">
              <X size={20} />
            </button>
            <span className="recording-dot" aria-hidden="true" />
            <span>
              Запись {Math.floor(recorder.seconds / 60)}:{String(recorder.seconds % 60).padStart(2, '0')}
            </span>
            <button type="button" className="composer-send" onClick={sendVoice} aria-label="Отправить голосовое">
              <SendHorizontal size={20} />
            </button>
          </div>
        ) : (
        <>
        <button type="button" className="composer-icon" onClick={() => fileInput.current?.click()} aria-label="Отправить фото" title="Фото">
          <ImagePlus size={20} />
        </button>
        <input ref={fileInput} type="file" accept={ALLOWED_IMAGE_TYPES.join(',')} hidden onChange={pickPhoto} />
        <label htmlFor="composer-text" className="visually-hidden">
          Сообщение
        </label>
        <textarea
          id="composer-text"
          className="composer-input"
          rows={1}
          value={text}
          onChange={onTextChange}
          onKeyDown={onKeyDown}
          onBlur={stopTyping}
          placeholder="Сообщение"
          maxLength={5000}
        />
        {text.trim() || !recorder.supported ? (
          <button type="submit" className="composer-send" disabled={!text.trim()} aria-label="Отправить">
            <SendHorizontal size={20} />
          </button>
        ) : (
          <button type="button" className="composer-send" onClick={startVoice} aria-label="Записать голосовое" title="Голосовое">
            <Mic size={20} />
          </button>
        )}
        </>
        )}
      </form>
      )}
    </section>
  )
}

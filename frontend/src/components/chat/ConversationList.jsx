import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { MessagesSquare } from 'lucide-react'
import Avatar from '../ui/Avatar'
import { EmptyState, ErrorState } from '../ui/Feedback'
import { chatApi } from '../../api'
import { useAsync } from '../../hooks/useAsync'
import { useAuth } from '../../context/AuthContext'
import { formatTime, isSameDay, formatDate } from '../../utils/format'
import './chat.css'

export function otherParticipant(conversation, myId) {
  return conversation.participants_info.find((person) => person.id !== myId) || conversation.participants_info[0]
}

function shortTime(value) {
  if (!value) return ''
  return isSameDay(value, new Date()) ? formatTime(value) : formatDate(value)
}

/*
  Список переписок. refreshKey — поменяйте, чтобы обновить список
  (например, когда в открытом чате пришло новое сообщение).
*/
export default function ConversationList({ activeId, refreshKey }) {
  const { user } = useAuth()
  const { data, loading, error, reload } = useAsync(() => chatApi.conversations({ page_size: 50 }), [])

  useEffect(() => {
    if (refreshKey) reload()
  }, [refreshKey, reload])

  // Без отдельного WebSocket для списка — обновляем раз в 20 секунд
  useEffect(() => {
    const timer = setInterval(reload, 20000)
    return () => clearInterval(timer)
  }, [reload])

  if (loading && !data) {
    return (
      <div className="conversation-list">
        {Array.from({ length: 5 }).map((_, index) => (
          <div key={index} className="conversation-item" aria-hidden="true">
            <div className="skeleton" style={{ width: 48, height: 48, borderRadius: '50%' }} />
            <div style={{ display: 'grid', gap: 6, flex: 1 }}>
              <div className="skeleton" style={{ height: 14, width: '50%' }} />
              <div className="skeleton" style={{ height: 12, width: '80%' }} />
            </div>
          </div>
        ))}
      </div>
    )
  }

  if (error) return <ErrorState error={error} onRetry={reload} />

  const conversations = data?.results || []

  if (!conversations.length) {
    return (
      <EmptyState
        icon={MessagesSquare}
        title="Сообщений пока нет"
        text="Напишите продавцу или мастеру со страницы объявления — переписка появится здесь."
        action="Смотреть товары"
        actionTo="/products"
      />
    )
  }

  return (
    <nav className="conversation-list" aria-label="Переписки">
      {conversations.map((conversation) => {
        const other = otherParticipant(conversation, user.id)
        const last = conversation.last_message
        const mine = last?.sender_id === user.id

        return (
          <Link
            key={conversation.id}
            to={`/messages/${conversation.id}`}
            className={`conversation-item ${String(conversation.id) === String(activeId) ? 'is-active' : ''}`}
          >
            <Avatar src={other.avatar} name={other.full_name || other.username} size={48} online={other.is_online} />
            <span className="conversation-text">
              <span className="conversation-top">
                <strong>{other.full_name || other.username}</strong>
                <small>{shortTime(last?.created_at || conversation.updated_at)}</small>
              </span>
              <span className="conversation-bottom">
                <span className="conversation-preview">
                  {last ? `${mine ? 'Вы: ' : ''}${last.text}` : 'Нет сообщений'}
                </span>
                {conversation.unread_count > 0 && <span className="unread-badge">{conversation.unread_count}</span>}
              </span>
            </span>
          </Link>
        )
      })}
    </nav>
  )
}

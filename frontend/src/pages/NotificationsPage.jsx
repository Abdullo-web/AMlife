import { Link, useNavigate } from 'react-router-dom'
import { BadgeCheck, Bell, CalendarDays, CheckCheck, Heart, MessageCircle, MessageSquare, Search, Star, TrendingDown, UserPlus } from 'lucide-react'
import Avatar from '../components/ui/Avatar'
import Button from '../components/ui/Button'
import Pagination from '../components/ui/Pagination'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { notificationsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useQueryParams } from '../hooks/useQueryParams'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { timeAgo } from '../utils/format'

// Как выглядит каждое уведомление: значок и текст
const VERBS = {
  message: { icon: MessageCircle, text: 'написал(а) вам' },
  post_like: { icon: Heart, text: 'нравится ваша публикация' },
  listing_like: { icon: Heart, text: 'нравится ваше объявление' },
  post_comment: { icon: MessageSquare, text: 'прокомментировал(а) публикацию' },
  listing_comment: { icon: MessageSquare, text: 'прокомментировал(а) объявление' },
  review: { icon: Star, text: 'оставил(а) отзыв' },
  follow: { icon: UserPlus, text: 'подписался(-ась) на вас' },
  verification: { icon: BadgeCheck, text: '— проверка продавца', system: true },
  saved_search: { icon: Search, text: 'разместил(а) объявление по вашему поиску' },
  price_drop: { icon: TrendingDown, text: 'снизил(а) цену на товар из избранного' },
  booking_new: { icon: CalendarDays, text: 'записался(-ась) к вам' },
  booking_status: { icon: CalendarDays, text: '' },
}

const PAGE_SIZE = 30

function announceRead() {
  window.dispatchEvent(new Event('amlife:notifications-read'))
}

export default function NotificationsPage() {
  useDocumentTitle('Уведомления')
  const navigate = useNavigate()
  const { params, setParams } = useQueryParams()
  const page = Number(params.page) || 1
  const { data, loading, error, reload, setData } = useAsync(
    () => notificationsApi.list({ page, page_size: PAGE_SIZE }),
    [page]
  )

  async function open(item) {
    if (!item.is_read) {
      notificationsApi.read(item.id).then(announceRead).catch(() => {})
      setData((current) => ({
        ...current,
        results: current.results.map((x) => (x.id === item.id ? { ...x, is_read: true } : x)),
      }))
    }
    if (item.url) navigate(item.url)
  }

  async function readAll() {
    await notificationsApi.readAll()
    setData((current) => ({ ...current, results: current.results.map((x) => ({ ...x, is_read: true })) }))
    announceRead()
  }

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  const hasUnread = data.results.some((item) => !item.is_read)

  return (
    <div className="page container narrow">
      <div className="page-head">
        <h1>Уведомления</h1>
        <Link to="/saved-searches" className="btn btn-sm btn-ghost">Мои поиски</Link>
        {hasUnread && (
          <Button size="sm" icon={<CheckCheck size={16} />} onClick={readAll}>
            Прочитать все
          </Button>
        )}
      </div>

      {data.results.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="Пока тихо"
          text="Здесь появятся сообщения, лайки, комментарии, отзывы и новые подписчики."
        />
      ) : (
        <div className="notifications">
          {data.results.map((item) => {
            const verb = VERBS[item.verb] || { icon: Bell, text: '' }
            const Icon = verb.icon
            return (
              <button
                type="button"
                key={item.id}
                className={`notification ${item.is_read ? '' : 'is-unread'}`}
                onClick={() => open(item)}
              >
                <span className="notification-avatar">
                  <Avatar src={item.actor.avatar} name={item.actor.full_name || item.actor.username} size={44} />
                  <span className={`notification-icon is-${item.verb}`}>
                    <Icon size={12} />
                  </span>
                </span>
                <span className="notification-body">
                  <span>
                    <strong>{verb.system ? 'AMlife' : `@${item.actor.username}`}</strong> {verb.text}
                  </span>
                  {item.text && <span className="notification-text">{item.text}</span>}
                  <small>{timeAgo(item.updated_at)}</small>
                </span>
                {!item.is_read && <span className="notification-dot" aria-label="Новое" />}
              </button>
            )
          })}
        </div>
      )}

      {data.count > PAGE_SIZE && (
        <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={(value) => setParams({ page: value })} />
      )}

      <p className="muted text-sm" style={{ marginTop: 'var(--space-6)' }}>
        Сообщения целиком — в разделе <Link to="/messages">Сообщения</Link>.
      </p>
    </div>
  )
}

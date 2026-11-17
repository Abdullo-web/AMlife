import { Link } from 'react-router-dom'
import { CalendarDays } from 'lucide-react'
import Avatar from '../components/ui/Avatar'
import Button from '../components/ui/Button'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { bookingsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useQueryParams } from '../hooks/useQueryParams'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage } from '../utils/errors'

const STATUS = {
  pending: { label: 'Ждёт подтверждения', className: 'badge-warm' },
  confirmed: { label: 'Подтверждена', className: 'badge-good' },
  cancelled: { label: 'Отменена', className: 'badge-neutral' },
  done: { label: 'Состоялась', className: 'badge-neutral' },
}
const when = new Intl.DateTimeFormat('ru-RU', { weekday: 'short', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })

function BookingCard({ booking, role, onChange }) {
  const toast = useToast()
  const other = role === 'master' ? booking.client : booking.master
  const future = new Date(booking.end) > new Date()

  async function act(action, text) {
    try {
      onChange(await bookingsApi[action](booking.id))
      toast.success(text)
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <div className={`booking-card ${booking.status === 'cancelled' ? 'is-cancelled' : ''}`}>
      <div className="booking-card-when">
        <CalendarDays size={18} />
        <strong>{when.format(new Date(booking.start))}</strong>
        <span className={`badge ${STATUS[booking.status].className}`}>{STATUS[booking.status].label}</span>
      </div>
      <Link to={other.profile_id ? `/users/${other.profile_id}` : '#'} className="seller-head">
        <Avatar src={other.avatar} name={other.full_name || other.username} size={36} />
        <span>
          <strong>{other.full_name || other.username}</strong>
          <small>{role === 'master' ? 'клиент' : 'мастер'} · @{other.username}</small>
        </span>
      </Link>
      {booking.service && <p className="text-sm">Услуга: {booking.service.title}</p>}
      {booking.comment && <p className="text-sm muted">«{booking.comment}»</p>}
      <div className="detail-owner-actions">
        {role === 'master' && booking.status === 'pending' && (
          <Button size="sm" variant="primary" onClick={() => act('confirm', 'Запись подтверждена')}>
            Подтвердить
          </Button>
        )}
        {role === 'master' && booking.status === 'confirmed' && !future && (
          <Button size="sm" onClick={() => act('done', 'Отмечено')}>
            Состоялась
          </Button>
        )}
        {['pending', 'confirmed'].includes(booking.status) && future && (
          <Button size="sm" variant="ghost" onClick={() => act('cancel', 'Запись отменена')}>
            Отменить
          </Button>
        )}
      </div>
    </div>
  )
}

export default function BookingsPage() {
  useDocumentTitle('Записи')
  const { user } = useAuth()
  const isMaster = user.profile.account_type === 'master'
  const { params, setParams } = useQueryParams()
  const role = params.role === 'master' && isMaster ? 'master' : params.role === 'client' || !isMaster ? 'client' : 'master'
  const { data, loading, error, reload, setData } = useAsync(() => bookingsApi.list({ role }), [role])

  const update = (booking) =>
    setData((page) => ({ ...page, results: page.results.map((x) => (x.id === booking.id ? booking : x)) }))

  const now = new Date()
  const list = data?.results || []
  const upcoming = list.filter((b) => new Date(b.end) >= now && ['pending', 'confirmed'].includes(b.status))
  const past = list.filter((b) => !upcoming.includes(b)).reverse()

  return (
    <div className="page container narrow">
      <div className="page-head">
        <h1>Записи</h1>
      </div>
      {isMaster && (
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={role === 'master'} className={`tab ${role === 'master' ? 'is-active' : ''}`} onClick={() => setParams({ role: 'master' })}>
            Записи ко мне
          </button>
          <button role="tab" aria-selected={role === 'client'} className={`tab ${role === 'client' ? 'is-active' : ''}`} onClick={() => setParams({ role: 'client' })}>
            Мои записи
          </button>
        </div>
      )}

      {loading ? (
        <PageLoader />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : list.length === 0 ? (
        <EmptyState
          icon={CalendarDays}
          title="Записей пока нет"
          text={role === 'master' ? 'Включите онлайн-запись в настройках профиля — клиенты смогут записываться сами.' : 'Откройте услугу мастера и нажмите «Записаться».'}
          action={role === 'master' ? 'Настроить расписание' : 'Найти мастера'}
          actionTo={role === 'master' ? '/profile/edit' : '/services'}
        />
      ) : (
        <>
          {upcoming.length > 0 && <h2 className="detail-section-title">Предстоящие</h2>}
          <div className="stack">
            {upcoming.map((b) => <BookingCard key={b.id} booking={b} role={role} onChange={update} />)}
          </div>
          {past.length > 0 && <h2 className="detail-section-title" style={{ marginTop: 'var(--space-6)' }}>Прошедшие и отменённые</h2>}
          <div className="stack">
            {past.map((b) => <BookingCard key={b.id} booking={b} role={role} onChange={update} />)}
          </div>
        </>
      )}
    </div>
  )
}

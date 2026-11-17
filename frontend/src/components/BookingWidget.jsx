import { useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { CalendarCheck } from 'lucide-react'
import Button from './ui/Button'
import { Alert } from './ui/Feedback'
import { bookingsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

const dayName = new Intl.DateTimeFormat('ru-RU', { weekday: 'short' })
const dayNum = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'short' })
// Понедельник = 0, как на сервере
const weekday = (date) => (date.getDay() + 6) % 7
const iso = (date) =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`

/*
  «Записаться к мастеру»: день -> свободное время -> комментарий -> записаться.
  <BookingWidget masterId={service.owner_id} serviceId={service.id} />
*/
export default function BookingWidget({ masterId, serviceId }) {
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const info = useAsync(() => bookingsApi.info(masterId), [masterId])
  const [open, setOpen] = useState(false)
  const [day, setDay] = useState(null)
  const [slot, setSlot] = useState(null)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const slots = useAsync(() => (day ? bookingsApi.slots(masterId, day) : null), [masterId, day])

  const days = useMemo(() => {
    if (!info.data?.enabled) return []
    const result = []
    const today = new Date()
    for (let i = 0; i <= info.data.days_ahead; i += 1) {
      const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() + i)
      if (info.data.weekdays.includes(weekday(date))) result.push(date)
    }
    return result
  }, [info.data])

  if (!info.data?.enabled || user?.id === masterId) return null

  function start() {
    if (!user) {
      navigate('/login', { state: { from: location.pathname } })
      return
    }
    setOpen(true)
    if (!day && days.length) setDay(iso(days[0]))
  }

  async function submit() {
    setSending(true)
    setError('')
    try {
      await bookingsApi.create({ master: masterId, start: slot, service: serviceId || null, comment: comment.trim() })
      toast.success('Вы записаны! Мастер подтвердит запись — придёт уведомление')
      navigate('/bookings?role=client')
    } catch (err) {
      setError(errorMessage(err))
      slots.reload()
      setSlot(null)
    } finally {
      setSending(false)
    }
  }

  if (!open) {
    return (
      <Button variant="primary" size="lg" icon={<CalendarCheck size={20} />} onClick={start}>
        Записаться
      </Button>
    )
  }

  return (
    <div className="booking-widget">
      <strong>Выберите день</strong>
      <div className="booking-days" role="radiogroup" aria-label="День">
        {days.map((date) => (
          <button
            type="button"
            key={iso(date)}
            role="radio"
            aria-checked={day === iso(date)}
            className={`booking-day ${day === iso(date) ? 'is-active' : ''}`}
            onClick={() => {
              setDay(iso(date))
              setSlot(null)
            }}
          >
            <small>{dayName.format(date)}</small>
            <span>{dayNum.format(date)}</span>
          </button>
        ))}
      </div>

      <strong>Свободное время</strong>
      {slots.loading ? (
        <p className="muted text-sm">Загружаем…</p>
      ) : !slots.data?.slots.length ? (
        <p className="muted text-sm">На этот день свободного времени нет — выберите другой.</p>
      ) : (
        <div className="booking-slots" role="radiogroup" aria-label="Время">
          {slots.data.slots.map((item) => (
            <button
              type="button"
              key={item.start}
              role="radio"
              aria-checked={slot === item.start}
              className={`booking-slot ${slot === item.start ? 'is-active' : ''}`}
              onClick={() => setSlot(item.start)}
            >
              {item.time}
            </button>
          ))}
        </div>
      )}

      <textarea
        className="textarea"
        rows={2}
        maxLength={500}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
        placeholder="Комментарий для мастера (необязательно)"
        aria-label="Комментарий"
      />
      {error && <Alert type="error">{error}</Alert>}
      <div className="form-actions">
        <Button variant="primary" disabled={!slot} loading={sending} onClick={submit}>
          Записаться
        </Button>
        <Button variant="ghost" onClick={() => setOpen(false)}>
          Отмена
        </Button>
      </div>
    </div>
  )
}

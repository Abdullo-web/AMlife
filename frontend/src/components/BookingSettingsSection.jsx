import { useEffect, useState } from 'react'
import Button from './ui/Button'
import { Alert } from './ui/Feedback'
import { bookingsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

const WEEKDAYS = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']

// Настройки профиля мастера: рабочие часы и длина сеанса для онлайн-записи
export default function BookingSettingsSection() {
  const toast = useToast()
  const { data, loading } = useAsync(() => bookingsApi.settings(), [])
  const [form, setForm] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!data) return
    const byDay = Object.fromEntries(data.hours.map((h) => [h.weekday, h]))
    setForm({
      is_enabled: data.is_enabled,
      slot_minutes: data.slot_minutes,
      days_ahead: data.days_ahead,
      days: WEEKDAYS.map((_, i) => ({
        on: Boolean(byDay[i]),
        start: byDay[i]?.start || '09:00',
        end: byDay[i]?.end || '18:00',
      })),
    })
  }, [data])

  if (loading || !form) return null

  const setDay = (index, patch) =>
    setForm({ ...form, days: form.days.map((day, i) => (i === index ? { ...day, ...patch } : day)) })

  async function save() {
    setSaving(true)
    setError('')
    try {
      await bookingsApi.saveSettings({
        is_enabled: form.is_enabled,
        slot_minutes: Number(form.slot_minutes),
        days_ahead: Number(form.days_ahead),
        hours: form.days.map((day, weekday) => ({ weekday, start: day.start, end: day.end })).filter((_, i) => form.days[i].on),
      })
      toast.success('Расписание сохранено')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="panel form">
      <h2 className="detail-section-title">Онлайн-запись</h2>
      <label className="check-row">
        <input type="checkbox" checked={form.is_enabled} onChange={(e) => setForm({ ...form, is_enabled: e.target.checked })} />
        Клиенты могут записываться на сайте
      </label>

      <div className="form-row">
        <label className="field">
          <span className="field-label">Длина сеанса</span>
          <select className="select" value={form.slot_minutes} onChange={(e) => setForm({ ...form, slot_minutes: e.target.value })}>
            {[15, 30, 45, 60, 90, 120, 180].map((m) => (
              <option key={m} value={m}>
                {m < 60 ? `${m} мин` : `${m / 60} ч`}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Запись вперёд</span>
          <select className="select" value={form.days_ahead} onChange={(e) => setForm({ ...form, days_ahead: e.target.value })}>
            {[7, 14, 30, 60].map((d) => (
              <option key={d} value={d}>
                на {d} дней
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="schedule">
        {form.days.map((day, index) => (
          <div key={WEEKDAYS[index]} className={`schedule-row ${day.on ? '' : 'is-off'}`}>
            <label className="check-row">
              <input type="checkbox" checked={day.on} onChange={(e) => setDay(index, { on: e.target.checked })} />
              {WEEKDAYS[index]}
            </label>
            {day.on ? (
              <span className="schedule-times">
                <input className="input" type="time" value={day.start} onChange={(e) => setDay(index, { start: e.target.value })} aria-label="Начало" />
                —
                <input className="input" type="time" value={day.end} onChange={(e) => setDay(index, { end: e.target.value })} aria-label="Конец" />
              </span>
            ) : (
              <span className="muted text-sm">выходной</span>
            )}
          </div>
        ))}
      </div>

      {error && <Alert type="error">{error}</Alert>}
      <div>
        <Button variant="primary" loading={saving} onClick={save}>
          Сохранить расписание
        </Button>
      </div>
    </section>
  )
}

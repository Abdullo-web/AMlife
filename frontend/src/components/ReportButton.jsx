import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Flag, X } from 'lucide-react'
import Button from './ui/Button'
import { Alert } from './ui/Feedback'
import { moderationApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

const REASONS = [
  ['spam', 'Спам или реклама'],
  ['fraud', 'Мошенничество'],
  ['offensive', 'Оскорбления'],
  ['prohibited', 'Запрещённый товар или услуга'],
  ['fake', 'Недостоверная информация'],
  ['other', 'Другое'],
]

/*
  Кнопка «Пожаловаться» и окно с причинами.
  <ReportButton type="product" id={product.id} />
  type: product | service | post | comment | listing_comment | user
*/
export default function ReportButton({ type, id, size = 'sm', label = 'Пожаловаться', variant = 'ghost' }) {
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [open, setOpen] = useState(false)

  function start() {
    if (!user) {
      navigate('/login', { state: { from: location.pathname } })
      return
    }
    setOpen(true)
  }

  return (
    <>
      <Button size={size} variant={variant} icon={<Flag size={16} />} onClick={start}>
        {label}
      </Button>
      {open && (
        <ReportDialog
          type={type}
          id={id}
          onClose={() => setOpen(false)}
          onSent={(text) => {
            setOpen(false)
            toast.success(text)
          }}
        />
      )}
    </>
  )
}

function ReportDialog({ type, id, onClose, onSent }) {
  const [reason, setReason] = useState('')
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const dialogRef = useRef(null)

  useEffect(() => {
    dialogRef.current?.focus()
    const onKey = (event) => event.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  async function submit(event) {
    event.preventDefault()
    if (!reason) {
      setError('Выберите причину')
      return
    }
    setSending(true)
    setError('')
    try {
      const result = await moderationApi.report({ type, id, reason, text: text.trim() })
      onSent(result.detail)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <form
        className="modal panel form"
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-title"
        ref={dialogRef}
        tabIndex={-1}
        onSubmit={submit}
      >
        <div className="modal-head">
          <h2 id="report-title">Пожаловаться</h2>
          <button type="button" className="icon-link" aria-label="Закрыть" onClick={onClose}>
            <X size={20} />
          </button>
        </div>
        <p className="muted text-sm">Жалобу увидит только модератор. Автор не узнает, кто пожаловался.</p>

        {error && <Alert type="error">{error}</Alert>}

        <div className="report-reasons" role="radiogroup" aria-label="Причина">
          {REASONS.map(([value, label]) => (
            <label key={value} className={`report-reason ${reason === value ? 'is-active' : ''}`}>
              <input type="radio" name="reason" value={value} checked={reason === value} onChange={() => setReason(value)} />
              {label}
            </label>
          ))}
        </div>

        <textarea
          className="textarea"
          value={text}
          maxLength={1000}
          onChange={(event) => setText(event.target.value)}
          placeholder="Подробности (необязательно)"
          aria-label="Подробности"
        />

        <div className="form-actions">
          <Button type="submit" variant="primary" loading={sending}>
            Отправить жалобу
          </Button>
          <Button variant="ghost" onClick={onClose}>
            Отмена
          </Button>
        </div>
      </form>
    </div>
  )
}

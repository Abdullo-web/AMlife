import { useState } from 'react'
import { BadgeCheck, FileUp } from 'lucide-react'
import Button from './ui/Button'
import { Alert } from './ui/Feedback'
import { profilesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../context/ToastContext'
import { errorMessage, fieldErrors } from '../utils/errors'
import { formatDate } from '../utils/format'

const ACCEPT = 'image/jpeg,image/png,image/webp,application/pdf'

// Настройки профиля: заявка на значок «Проверенный продавец» (только магазины и мастера)
export default function VerificationSection() {
  const toast = useToast()
  const { data, loading, setData } = useAsync(() => profilesApi.verification(), [])
  const [file, setFile] = useState(null)
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  if (loading || !data) return null
  const request = data.request

  async function submit() {
    if (!file) {
      setError('Выберите фото или PDF документа')
      return
    }
    setSending(true)
    setError('')
    try {
      setData(await profilesApi.sendVerification(file, note.trim()))
      setFile(null)
      toast.success('Документ отправлен на проверку')
    } catch (err) {
      setError(fieldErrors(err).document || errorMessage(err))
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="panel form">
      <h2 className="detail-section-title">
        Проверенный продавец <BadgeCheck size={18} className="verified-badge" />
      </h2>

      {data.is_verified ? (
        <Alert type="success">Документы проверены — у вас значок «Проверенный продавец».</Alert>
      ) : request?.status === 'pending' ? (
        <Alert>Заявка от {formatDate(request.created_at)} на проверке. Обычно это занимает 1–2 дня.</Alert>
      ) : (
        <>
          <p className="muted text-sm">
            Загрузите паспорт, патент или свидетельство ИП. Документ увидит только администратор — на сайте его не
            будет. Покупатели больше доверяют продавцам со значком ✔.
          </p>
          {request?.status === 'rejected' && (
            <Alert type="warning">
              Прошлая заявка отклонена{request.admin_comment ? `: ${request.admin_comment}` : ''}. Можно отправить снова.
            </Alert>
          )}
          {error && <Alert type="error">{error}</Alert>}
          <label className="btn">
            <FileUp size={18} /> {file ? file.name : 'Выбрать файл (фото или PDF до 10 МБ)'}
            <input type="file" accept={ACCEPT} hidden onChange={(event) => setFile(event.target.files[0] || null)} />
          </label>
          <input
            className="input"
            value={note}
            maxLength={500}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Комментарий (необязательно), например: ИП Алиев, патент №…"
            aria-label="Комментарий"
          />
          <div>
            <Button variant="primary" loading={sending} onClick={submit}>
              Отправить на проверку
            </Button>
          </div>
        </>
      )}
    </section>
  )
}

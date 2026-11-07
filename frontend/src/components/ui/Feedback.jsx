import { CircleAlert, Info, TriangleAlert, CircleCheck } from 'lucide-react'
import Button from './Button'
import { errorMessage } from '../../utils/errors'

export function PageLoader() {
  return (
    <div className="center-box" aria-label="Загрузка">
      <span className="spinner spinner-lg" />
    </div>
  )
}

export function EmptyState({ icon: Icon = Info, title, text, action, actionTo, onAction }) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={24} />
      </div>
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {action && (
        <Button variant="primary" to={actionTo} onClick={onAction}>
          {action}
        </Button>
      )}
    </div>
  )
}

// Ошибка загрузки с кнопкой "Повторить"
export function ErrorState({ error, onRetry }) {
  const notFound = error?.response?.status === 404
  return (
    <EmptyState
      icon={CircleAlert}
      title={notFound ? 'Ничего не нашлось' : 'Не удалось загрузить'}
      text={notFound ? 'Возможно, объявление удалили или ссылка устарела.' : errorMessage(error)}
      action={notFound ? 'На главную' : onRetry ? 'Повторить' : null}
      actionTo={notFound ? '/' : undefined}
      onAction={notFound ? undefined : onRetry}
    />
  )
}

const ALERT_ICONS = { error: CircleAlert, warning: TriangleAlert, success: CircleCheck, info: Info }

export function Alert({ type = 'info', children }) {
  const Icon = ALERT_ICONS[type]
  return (
    <div className={`alert alert-${type}`} role={type === 'error' ? 'alert' : undefined}>
      <Icon size={18} />
      <div>{children}</div>
    </div>
  )
}

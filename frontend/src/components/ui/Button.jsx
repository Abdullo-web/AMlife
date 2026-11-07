import { Link } from 'react-router-dom'

/*
  <Button variant="primary" size="lg" loading={saving}>Сохранить</Button>
  <Button to="/products">Ссылка в виде кнопки</Button>

  variant: primary | dark | ghost | danger | (по умолчанию — светлая)
  size: sm | lg
*/
export default function Button({
  variant,
  size,
  block,
  icon,
  loading,
  to,
  className = '',
  children,
  disabled,
  type = 'button',
  ...props
}) {
  const classes = [
    'btn',
    variant && `btn-${variant}`,
    size && `btn-${size}`,
    block && 'btn-block',
    icon && (children === undefined || children === null || children === false) && 'btn-icon',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  const content = (
    <>
      {loading ? <span className="spinner" aria-hidden="true" /> : icon}
      {children}
    </>
  )

  if (to) {
    return (
      <Link to={to} className={classes} {...props}>
        {content}
      </Link>
    )
  }

  return (
    <button type={type} className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {content}
    </button>
  )
}

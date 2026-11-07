import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import Button from '../components/ui/Button'
import Field from '../components/ui/Field'
import { Alert } from '../components/ui/Feedback'
import { useAuth } from '../context/AuthContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage } from '../utils/errors'
import { PHONE_PREFIX, formatLoginInput } from '../utils/format'

export default function LoginPage() {
  useDocumentTitle('Вход')
  const { login, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = location.state?.from || '/'

  // +992 стоит сразу: дальше 9 цифр номера. Начали печатать буквы — это имя пользователя
  // После восстановления пароля сюда приходит номер — подставляем его
  const [values, setValues] = useState({ username: location.state?.login || PHONE_PREFIX, password: '' })
  const [errors, setErrors] = useState({})
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)

  if (isAuthenticated) return <Navigate to={from} replace />

  const change = (key) => (event) => setValues({ ...values, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    const found = {}
    const loginValue = values.username.trim()
    if (!loginValue || loginValue === PHONE_PREFIX) found.username = 'Введите имя пользователя или телефон'
    if (!values.password) found.password = 'Введите пароль'
    setErrors(found)
    if (Object.keys(found).length) return

    setLoading(true)
    try {
      await login(values.username.trim(), values.password)
      navigate(from, { replace: true })
    } catch (error) {
      setErrors({
        common:
          error.response?.status === 401
            ? 'Неверное имя пользователя, телефон или пароль.'
            : errorMessage(error),
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <h1>Вход</h1>
      <p className="auth-lead">Рады видеть снова</p>

      <form className="form" onSubmit={submit} noValidate>
        {errors.common && <Alert type="error">{errors.common}</Alert>}
        {!errors.common && location.state?.notice && <Alert type="success">{location.state.notice}</Alert>}

        <Field label="Имя пользователя или телефон" error={errors.username}>
          <input
            className="input"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            value={values.username}
            onChange={(event) => setValues({ ...values, username: formatLoginInput(event.target.value) })}
            autoFocus
          />
        </Field>

        <Field label="Пароль" error={errors.password} controlId="login-password">
          <div style={{ position: 'relative' }}>
            <input
              id="login-password"
              aria-invalid={errors.password ? true : undefined}
              className="input"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              value={values.password}
              onChange={change('password')}
              style={{ paddingRight: 48 }}
            />
            <button
              type="button"
              className="icon-link"
              style={{ position: 'absolute', right: 2, top: 2 }}
              aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>
        </Field>

        <div className="auth-forgot">
          <Link to="/forgot-password">Забыли пароль?</Link>
        </div>

        <Button type="submit" variant="primary" size="lg" block loading={loading}>
          Войти
        </Button>
      </form>

      <p className="auth-switch">
        Ещё нет аккаунта? <Link to="/register" state={location.state}>Зарегистрироваться</Link>
      </p>
    </>
  )
}

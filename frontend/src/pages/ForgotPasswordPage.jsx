import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import Button from '../components/ui/Button'
import Field from '../components/ui/Field'
import PhoneInput from '../components/ui/PhoneInput'
import { Alert } from '../components/ui/Feedback'
import { authApi } from '../api'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage, fieldErrors } from '../utils/errors'
import { PHONE_DIGITS, PHONE_PREFIX, formatPhone } from '../utils/format'

/*
  Восстановление пароля:
    1) номер телефона → SMS с кодом из 6 цифр;
    2) код + новый пароль → вход с новым паролем.
*/

// Таймер «отправить код ещё раз через N секунд»
function useCountdown() {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (seconds <= 0) return undefined
    const timer = setTimeout(() => setSeconds((value) => value - 1), 1000)
    return () => clearTimeout(timer)
  }, [seconds])
  return [seconds, setSeconds]
}

export default function ForgotPasswordPage() {
  useDocumentTitle('Восстановление пароля')
  const navigate = useNavigate()

  const [step, setStep] = useState('phone')
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)
  const [resendIn, setResendIn] = useCountdown()

  const fullPhone = PHONE_PREFIX + phone

  async function sendCode() {
    if (phone.length !== PHONE_DIGITS) {
      setErrors({ phone: 'Нужно 9 цифр' })
      return false
    }
    setLoading(true)
    setErrors({})
    try {
      const result = await authApi.requestPasswordReset(fullPhone)
      setResendIn(result.resend_in || 60)
      return true
    } catch (error) {
      const byField = fieldErrors(error)
      setErrors({ ...byField, common: Object.keys(byField).length ? '' : errorMessage(error) })
      return false
    } finally {
      setLoading(false)
    }
  }

  async function submitPhone(event) {
    event.preventDefault()
    if (await sendCode()) setStep('code')
  }

  async function submitCode(event) {
    event.preventDefault()
    const found = {}
    if (code.length !== 6) found.code = 'Введите 6 цифр из SMS'
    if (password.length < 8) found.new_password = 'Не короче 8 символов'
    else if (/^\d+$/.test(password)) found.new_password = 'Пароль не может состоять только из цифр'
    setErrors(found)
    if (Object.keys(found).length) return

    setLoading(true)
    try {
      await authApi.confirmPasswordReset({ phone: fullPhone, code, new_password: password })
      navigate('/login', {
        replace: true,
        state: { notice: 'Пароль изменён. Войдите с новым паролем.', login: formatPhone(fullPhone) },
      })
    } catch (error) {
      const byField = fieldErrors(error)
      const codeError = error.response?.data?.code
      if (Array.isArray(codeError)) byField.code = codeError[0]
      setErrors({ ...byField, common: Object.keys(byField).length ? '' : errorMessage(error) })
    } finally {
      setLoading(false)
    }
  }

  if (step === 'phone') {
    return (
      <>
        <h1>Забыли пароль?</h1>
        <p className="auth-lead">Отправим SMS с кодом на номер, указанный при регистрации</p>

        <form className="form" onSubmit={submitPhone} noValidate>
          {errors.common && <Alert type="error">{errors.common}</Alert>}

          <Field label="Телефон" error={errors.phone}>
            <PhoneInput value={phone} onChange={setPhone} autoFocus />
          </Field>

          <Button type="submit" variant="primary" size="lg" block loading={loading}>
            Получить код
          </Button>
        </form>

        <p className="auth-switch">
          Вспомнили пароль? <Link to="/login">Войти</Link>
        </p>
      </>
    )
  }

  return (
    <>
      <h1>Новый пароль</h1>
      <p className="auth-lead">
        Если номер {formatPhone(fullPhone)} зарегистрирован, на него пришло SMS с кодом
      </p>

      <form className="form" onSubmit={submitCode} noValidate>
        {errors.common && <Alert type="error">{errors.common}</Alert>}

        <Field label="Код из SMS" error={errors.code}>
          <input
            className="input code-input"
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="000000"
            maxLength={6}
            value={code}
            onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
            autoFocus
          />
        </Field>

        <Field label="Новый пароль" hint="Не короче 8 символов, не только цифры" error={errors.new_password} controlId="reset-password">
          <div style={{ position: 'relative' }}>
            <input
              id="reset-password"
              aria-invalid={errors.new_password ? true : undefined}
              className="input"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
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

        <Button type="submit" variant="primary" size="lg" block loading={loading}>
          Сменить пароль
        </Button>
      </form>

      <p className="auth-switch">
        {resendIn > 0 ? (
          <span>Отправить код ещё раз через {resendIn} с</span>
        ) : (
          <button type="button" className="link-button" onClick={sendCode} disabled={loading}>
            Отправить код ещё раз
          </button>
        )}
        {' · '}
        <button
          type="button"
          className="link-button"
          onClick={() => {
            setStep('phone')
            setCode('')
            setErrors({})
          }}
        >
          Другой номер
        </button>
      </p>
    </>
  )
}

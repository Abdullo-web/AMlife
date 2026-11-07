import { useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, ShoppingBag, Store, Wrench } from 'lucide-react'
import Button from '../components/ui/Button'
import Field from '../components/ui/Field'
import PhoneInput from '../components/ui/PhoneInput'
import UsernameInput from '../components/ui/UsernameInput'
import { Alert } from '../components/ui/Feedback'
import { useAuth } from '../context/AuthContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { ACCOUNT_TYPES } from '../config'
import { errorMessage, fieldErrors } from '../utils/errors'
import { PHONE_DIGITS, PHONE_PREFIX, usernameError } from '../utils/format'

const TYPE_ICONS = { customer: ShoppingBag, shop: Store, master: Wrench }

function validate(values) {
  const errors = {}
  const nameError = usernameError(values.username)
  if (nameError) errors.username = nameError

  if (!values.phone_number) errors.phone_number = 'Укажите номер телефона'
  else if (values.phone_number.length !== PHONE_DIGITS) errors.phone_number = 'Нужно 9 цифр'

  if (values.password.length < 8) errors.password = 'Не короче 8 символов'
  else if (/^\d+$/.test(values.password)) errors.password = 'Пароль не может состоять только из цифр'

  return errors
}

export default function RegisterPage() {
  useDocumentTitle('Регистрация')
  const { register, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [values, setValues] = useState({
    full_name: '',
    username: '',
    phone_number: '',
    password: '',
    account_type: 'customer',
  })
  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  // Сразу после регистрации переходим сами (к форме товара или услуги),
  // поэтому переадресация "уже вошёл → на главную" не должна сработать
  const justRegistered = useRef(false)

  if (isAuthenticated && !justRegistered.current) {
    return <Navigate to={location.state?.from || '/'} replace />
  }

  const change = (key) => (event) => setValues({ ...values, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length) return

    setLoading(true)
    justRegistered.current = true
    try {
      await register({
        ...values,
        username: values.username.trim(),
        full_name: values.full_name.trim(),
        phone_number: PHONE_PREFIX + values.phone_number,
      })
      const next = values.account_type === 'shop' ? '/products/new' : values.account_type === 'master' ? '/services/new' : '/'
      navigate(location.state?.from || next, { replace: true })
    } catch (error) {
      justRegistered.current = false
      const byField = fieldErrors(error)
      setErrors({ ...byField, common: Object.keys(byField).length ? '' : errorMessage(error) })
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <h1>Регистрация</h1>
      <p className="auth-lead">Покупайте, продавайте и находите мастеров</p>

      <form className="form" onSubmit={submit} noValidate>
        {errors.common && <Alert type="error">{errors.common}</Alert>}

        <div className="field">
          <span className="field-label">Кто вы</span>
          <div className="choice-grid cols-3" role="radiogroup" aria-label="Тип аккаунта">
            {Object.entries(ACCOUNT_TYPES).map(([value, info]) => {
              const Icon = TYPE_ICONS[value]
              return (
                <button
                  type="button"
                  key={value}
                  role="radio"
                  aria-checked={values.account_type === value}
                  className={`choice ${values.account_type === value ? 'is-active' : ''}`}
                  onClick={() => setValues({ ...values, account_type: value })}
                >
                  <Icon size={20} />
                  <strong>{info.label}</strong>
                  <span>{info.hint}</span>
                </button>
              )
            })}
          </div>
        </div>

        <Field label="Имя или название магазина" hint="Его увидят другие пользователи" error={errors.full_name}>
          <input className="input" autoComplete="name" value={values.full_name} onChange={change('full_name')} />
        </Field>

        <Field
          label="Имя пользователя"
          required
          hint="Латинские буквы, цифры, точка и _. Для входа"
          error={errors.username}
        >
          <UsernameInput value={values.username} onChange={(username) => setValues({ ...values, username })} />
        </Field>

        <Field label="Телефон" required hint="9 цифр после +992. По номеру тоже можно входить" error={errors.phone_number}>
          <PhoneInput
            value={values.phone_number}
            onChange={(digits) => setValues({ ...values, phone_number: digits })}
          />
        </Field>

        <Field
          label="Пароль"
          required
          hint="Не короче 8 символов, не только цифры"
          error={errors.password}
          controlId="register-password"
        >
          <div style={{ position: 'relative' }}>
            <input
              id="register-password"
              aria-invalid={errors.password ? true : undefined}
              className="input"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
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

        <Button type="submit" variant="primary" size="lg" block loading={loading}>
          Создать аккаунт
        </Button>
      </form>

      <p className="auth-switch">
        Уже есть аккаунт? <Link to="/login" state={location.state}>Войти</Link>
      </p>
    </>
  )
}

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ShoppingBag, Store, Wrench } from 'lucide-react'
import Button from '../components/ui/Button'
import Field from '../components/ui/Field'
import ImageInput from '../components/ui/ImageInput'
import { Alert, PageLoader } from '../components/ui/Feedback'
import { authApi, profilesApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { ACCOUNT_TYPES } from '../config'
import { errorMessage, fieldErrors } from '../utils/errors'
import { formatPhone } from '../utils/format'
import BlockedUsers from '../components/BlockedUsers'
import VerificationSection from '../components/VerificationSection'
import BookingSettingsSection from '../components/BookingSettingsSection'

const TYPE_ICONS = { customer: ShoppingBag, shop: Store, master: Wrench }

export default function EditProfilePage() {
  useDocumentTitle('Настройки профиля')
  const { user, refreshUser } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()

  const [values, setValues] = useState(null)
  const [email, setEmail] = useState('')
  const [avatar, setAvatar] = useState(null)
  const [banner, setBanner] = useState(null)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!user) return
    const { full_name, bio, city, address, account_type } = user.profile
    setValues({ full_name, bio, city, address, account_type })
    setEmail(user.email || '')
  }, [user])

  if (!values) return <PageLoader />

  const change = (key) => (event) => setValues({ ...values, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    if (!values.full_name.trim()) {
      setErrors({ full_name: 'Укажите имя' })
      return
    }

    setSaving(true)
    setErrors({})
    try {
      await profilesApi.updateMe({ ...values, ...(avatar ? { avatar } : {}), ...(banner ? { banner } : {}) })
      if (email !== (user.email || '')) await authApi.updateMe({ email })
      await refreshUser()
      toast.success('Профиль сохранён')
      navigate('/profile')
    } catch (error) {
      setErrors({ ...fieldErrors(error), common: errorMessage(error, 'Проверьте поля формы.') })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="page container form-page">
      <div className="narrow">
        <div className="page-head">
          <h1>Настройки профиля</h1>
        </div>

        <form className="form" onSubmit={submit} noValidate>
          {errors.common && <Alert type="error">{errors.common}</Alert>}

          <section className="panel form">
            <h2 className="panel-title">Фото и имя</h2>
            <ImageInput
              round
              value={avatar}
              current={user.profile.avatar}
              onChange={setAvatar}
              onError={(text) => setErrors({ ...errors, avatar: text })}
            />
            {errors.avatar && <span className="field-error">{errors.avatar}</span>}

            {user.profile.account_type !== 'customer' && (
              <Field label="Баннер страницы" hint="Широкая картинка вверху вашего профиля, лучше 1500×500" error={errors.banner}>
                <ImageInput
                  value={banner}
                  current={user.profile.banner}
                  onChange={setBanner}
                  onError={(text) => setErrors({ ...errors, banner: text })}
                />
              </Field>
            )}

            <Field label="Имя или название магазина" required error={errors.full_name}>
              <input className="input" value={values.full_name} onChange={change('full_name')} maxLength={150} />
            </Field>

            <Field label="О себе" hint="Чем занимаетесь, сколько лет опыта, часы работы" error={errors.bio}>
              <textarea className="textarea" value={values.bio} onChange={change('bio')} />
            </Field>
          </section>

          <section className="panel form">
            <h2 className="panel-title">Тип аккаунта</h2>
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
            <p className="field-hint">Товары размещают магазины, услуги — мастера.</p>
          </section>

          <section className="panel form">
            <h2 className="panel-title">Контакты</h2>
            <div className="form-row">
              <Field label="Город" error={errors.city}>
                <input className="input" value={values.city} onChange={change('city')} />
              </Field>
              <Field label="Адрес" error={errors.address}>
                <input className="input" value={values.address} onChange={change('address')} />
              </Field>
            </div>
            <div className="form-row">
              <Field label="Телефон" hint="Виден только вам">
                <input className="input" value={formatPhone(user.phone_number)} disabled />
              </Field>
              <Field label="Email" error={errors.email}>
                <input className="input" type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
              </Field>
            </div>
          </section>

          <div className="form-actions">
            <Button type="submit" variant="primary" size="lg" loading={saving}>
              Сохранить
            </Button>
            <Button size="lg" variant="ghost" onClick={() => navigate('/profile')}>
              Отмена
            </Button>
          </div>
        </form>
        {user.profile.account_type === 'master' && <BookingSettingsSection />}
        {user.profile.account_type !== 'customer' && <VerificationSection />}
        <BlockedUsers />
      </div>
    </div>
  )
}

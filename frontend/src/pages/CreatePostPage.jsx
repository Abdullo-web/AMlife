import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Button from '../components/ui/Button'
import Field from '../components/ui/Field'
import ImageInput from '../components/ui/ImageInput'
import { Alert, ErrorState, PageLoader } from '../components/ui/Feedback'
import { postsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage, fieldErrors } from '../utils/errors'

export default function CreatePostPage() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  useDocumentTitle(isEdit ? 'Изменить публикацию' : 'Новая публикация')
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()

  const existing = useAsync(() => (isEdit ? postsApi.get(id) : null), [id])
  const [values, setValues] = useState({ title: '', description: '' })
  const [image, setImage] = useState(null)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (existing.data) setValues({ title: existing.data.title, description: existing.data.description })
  }, [existing.data])

  if (isEdit && existing.loading) return <PageLoader />
  if (isEdit && existing.error) return <div className="page container"><ErrorState error={existing.error} /></div>

  const change = (key) => (event) => setValues({ ...values, [key]: event.target.value })

  async function submit(event) {
    event.preventDefault()
    const found = {}
    if (values.title.trim().length < 2) found.title = 'Заголовок — не короче 2 символов'
    if (!values.description.trim()) found.description = 'Напишите текст публикации'
    setErrors(found)
    if (Object.keys(found).length) return

    setSaving(true)
    try {
      const payload = { title: values.title.trim(), description: values.description.trim(), ...(image ? { image } : {}) }
      const saved = isEdit ? await postsApi.update(id, payload) : await postsApi.create(payload)
      toast.success(isEdit ? 'Изменения сохранены' : 'Публикация опубликована')
      navigate(`/posts/${saved.id}`)
    } catch (error) {
      setErrors({ ...fieldErrors(error), common: errorMessage(error, 'Проверьте поля формы.') })
    } finally {
      setSaving(false)
    }
  }

  const notMine = isEdit && existing.data && existing.data.author_id !== user.id

  return (
    <div className="page container form-page">
      <div className="narrow">
        <div className="page-head">
          <h1>{isEdit ? 'Изменить публикацию' : 'Новая публикация'}</h1>
        </div>

        {notMine ? (
          <Alert type="error">Это публикация другого пользователя.</Alert>
        ) : (
          <form className="form" onSubmit={submit} noValidate>
            {errors.common && <Alert type="error">{errors.common}</Alert>}

            <section className="panel form">
              <Field label="Заголовок" required error={errors.title}>
                <input className="input" value={values.title} onChange={change('title')} maxLength={200} />
              </Field>
              <Field label="Текст" required error={errors.description}>
                <textarea
                  className="textarea"
                  style={{ minHeight: 200 }}
                  value={values.description}
                  onChange={change('description')}
                  placeholder="Расскажите о работе, новинке или поделитесь советом"
                />
              </Field>
              <Field label="Фото" hint="Необязательно" error={errors.image}>
                <ImageInput
                  value={image}
                  current={existing.data?.image}
                  onChange={setImage}
                  onError={(text) => setErrors({ ...errors, image: text })}
                />
              </Field>
            </section>

            <div className="form-actions">
              <Button type="submit" variant="primary" size="lg" loading={saving}>
                {isEdit ? 'Сохранить изменения' : 'Опубликовать'}
              </Button>
              <Button size="lg" variant="ghost" onClick={() => navigate(-1)}>
                Отмена
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}

import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Button from './ui/Button'
import Field from './ui/Field'
import ImageInput from './ui/ImageInput'
import GalleryInput from './ui/GalleryInput'
import { Alert, ErrorState, PageLoader } from './ui/Feedback'
import { categoriesApi, smartApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage, fieldErrors } from '../utils/errors'

/*
  Форма товара или услуги (создание и редактирование).
  kind: настройки из CreateProductPage / CreateServicePage.
*/
// «Похожие продаются за …» — по объявлениям той же категории со схожим названием
function PriceHint({ kind, category, title, excludeId }) {
  const [hint, setHint] = useState(null)
  useEffect(() => {
    if (!category) {
      setHint(null)
      return undefined
    }
    const timer = setTimeout(() => {
      smartApi
        .priceHint({ kind, category, title: title.trim(), ...(excludeId ? { exclude: excludeId } : {}) })
        .then(setHint)
        .catch(() => setHint(null))
    }, 400)
    return () => clearTimeout(timer)
  }, [kind, category, title, excludeId])

  if (!hint) return null
  const fmt = (value) => Number(value).toLocaleString('ru-RU')
  return (
    <p className="price-hint" role="status">
      💡 {hint.scope === 'similar' ? 'Похожие' : 'В этой категории'} продаются за{' '}
      <strong>
        {fmt(hint.low)}–{fmt(hint.high)} сом.
      </strong>{' '}
      (в среднем {fmt(hint.median)}, по {hint.count} объявлениям)
    </p>
  )
}

export default function ListingForm({ kind }) {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()

  const { data: categories } = useAsync(() => categoriesApi.list(), [])
  const existing = useAsync(() => (isEdit ? kind.api.get(id) : null), [id])

  const [values, setValues] = useState({
    title: '',
    category: '',
    price: '',
    city: user.profile.city || 'Dushanbe',
    description: '',
  })
  const [image, setImage] = useState(null)
  // Доп. фото: новые файлы отправим после сохранения, удалённые старые — сразу
  const [extraFiles, setExtraFiles] = useState([])
  const [extraCurrent, setExtraCurrent] = useState([])
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (existing.data) {
      const { title, category, price, city, description } = existing.data
      setValues({ title, category: String(category), price: price ?? '', city, description })
      setExtraCurrent(existing.data.images || [])
    }
  }, [existing.data])

  // Товары — только магазинам, услуги — только мастерам (так решает backend)
  const allowed = user.is_staff || user.profile.account_type === kind.accountType
  if (!allowed && !isEdit) {
    return (
      <Alert type="warning">
        {kind.notAllowed} <Link to="/profile/edit">Сменить тип аккаунта</Link>
      </Alert>
    )
  }

  if (isEdit && existing.loading) return <PageLoader />
  if (isEdit && existing.error) return <ErrorState error={existing.error} onRetry={existing.reload} />
  if (isEdit && existing.data && existing.data.owner_id !== user.id && !user.is_staff) {
    return <Alert type="error">Это объявление принадлежит другому пользователю.</Alert>
  }

  const change = (key) => (event) => setValues({ ...values, [key]: event.target.value })

  function validate() {
    const found = {}
    if (values.title.trim().length < 2) found.title = 'Название — не короче 2 символов'
    if (!values.category) found.category = 'Выберите категорию'
    if (!values.description.trim()) found.description = 'Опишите товар или услугу'
    if (kind.priceRequired && values.price === '') found.price = 'Укажите цену'
    if (values.price !== '' && Number(values.price) < 0) found.price = 'Цена не может быть отрицательной'
    return found
  }

  async function submit(event) {
    event.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length) return

    const payload = {
      ...values,
      title: values.title.trim(),
      city: values.city.trim() || 'Dushanbe',
      // Пустая цена = «по договорённости» (null)
      price: values.price === '' ? null : values.price,
    }
    if (image) payload.image = image

    setSaving(true)
    try {
      const saved = isEdit ? await kind.api.update(id, payload) : await kind.api.create(payload)
      if (extraFiles.length) {
        try {
          await kind.api.addImages(saved.id, extraFiles)
        } catch (error) {
          // Объявление уже сохранено — сообщаем, но не теряем его
          toast.error(`Объявление сохранено, но доп. фото не загрузились: ${errorMessage(error)}`)
        }
      }
      toast.success(isEdit ? 'Изменения сохранены' : kind.createdText)
      navigate(`${kind.path}/${saved.id}`)
    } catch (error) {
      setErrors({ ...fieldErrors(error), common: errorMessage(error, 'Проверьте поля формы.') })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="form" onSubmit={submit} noValidate>
      {errors.common && <Alert type="error">{errors.common}</Alert>}

      <section className="panel form">
        <Field label="Фото" hint="Хорошее фото — главное в объявлении. Его также используют в поиске по фото." error={errors.image}>
          <ImageInput
            value={image}
            current={existing.data?.image}
            onChange={setImage}
            onError={(text) => setErrors({ ...errors, image: text })}
          />
        </Field>

        <Field label="Ещё фото" hint="До 9 штук: с разных сторон, детали, комплектация" error={errors.images}>
          <GalleryInput
            current={extraCurrent}
            files={extraFiles}
            onFilesChange={setExtraFiles}
            onError={(text) => setErrors({ ...errors, images: text })}
            onRemoveCurrent={async (photo) => {
              try {
                await kind.api.removeImage(id, photo.id)
                setExtraCurrent((list) => list.filter((item) => item.id !== photo.id))
              } catch (error) {
                toast.error(errorMessage(error))
              }
            }}
          />
        </Field>
      </section>

      <section className="panel form">
        <Field label="Название" required error={errors.title}>
          <input className="input" value={values.title} onChange={change('title')} maxLength={200} placeholder={kind.titlePlaceholder} />
        </Field>

        <div className="form-row">
          <Field label="Категория" required error={errors.category}>
            <select className="select" value={values.category} onChange={change('category')}>
              <option value="">Выберите</option>
              {(categories || []).map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </Field>

          <Field
            label={kind.priceLabel}
            required={kind.priceRequired}
            hint={kind.priceRequired ? 'В сомони' : 'Оставьте пустым, если цена по договорённости'}
            error={errors.price}
          >
            <input className="input" type="number" min="0" step="0.01" inputMode="decimal" value={values.price} onChange={change('price')} />
          </Field>
        </div>
        <PriceHint kind={kind.path === '/services' ? 'service' : 'product'} category={values.category} title={values.title} excludeId={id} />

        <Field label="Город" error={errors.city}>
          <input className="input" value={values.city} onChange={change('city')} maxLength={100} />
        </Field>

        <Field label="Описание" required error={errors.description}>
          <textarea className="textarea" value={values.description} onChange={change('description')} placeholder={kind.descriptionPlaceholder} />
        </Field>
      </section>

      {categories && !categories.length && (
        <Alert type="warning">Категорий пока нет — их добавляет администратор в /admin/.</Alert>
      )}

      <div className="form-actions">
        <Button type="submit" variant="primary" size="lg" loading={saving}>
          {isEdit ? 'Сохранить изменения' : kind.submitText}
        </Button>
        <Button size="lg" variant="ghost" onClick={() => navigate(-1)}>
          Отмена
        </Button>
      </div>
    </form>
  )
}

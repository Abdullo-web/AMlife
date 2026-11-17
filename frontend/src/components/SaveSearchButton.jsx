import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { BellPlus, BellRing } from 'lucide-react'
import Button from './ui/Button'
import { savedSearchesApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

/*
  «Сохранить поиск»: текущие слова и фильтры страницы -> уведомление,
  когда появится новое подходящее объявление. kind: product | service
*/
export default function SaveSearchButton({ kind, params }) {
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const [saved, setSaved] = useState(false)
  const [saving, setSaving] = useState(false)

  const values = {
    kind,
    query: params.search || '',
    category: params.category || null,
    city: params.city || '',
    price_min: params.price_min || null,
    price_max: params.price_max || null,
  }
  const hasFilters = values.query || values.category || values.city || values.price_min || values.price_max

  if (!hasFilters) return null

  async function save() {
    if (!user) {
      navigate('/login', { state: { from: location.pathname + location.search } })
      return
    }
    setSaving(true)
    try {
      const result = await savedSearchesApi.create(values)
      setSaved(true)
      toast.success(`Сохранено: «${result.label}». Сообщим о новых объявлениях`)
    } catch (error) {
      toast.error(errorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Button
      size="sm"
      icon={saved ? <BellRing size={16} /> : <BellPlus size={16} />}
      onClick={save}
      loading={saving}
      disabled={saved}
      title="Сообщить, когда появятся новые объявления по этому поиску"
    >
      {saved ? 'Поиск сохранён' : 'Сохранить поиск'}
    </Button>
  )
}

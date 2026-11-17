import { Link } from 'react-router-dom'
import { BellRing, Search, Trash2 } from 'lucide-react'
import Button from '../components/ui/Button'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { savedSearchesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../context/ToastContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'

// Адрес каталога с теми же фильтрами, что в сохранённом поиске
function searchUrl(item) {
  const params = new URLSearchParams()
  if (item.query) params.set('search', item.query)
  if (item.category) params.set('category', item.category)
  if (item.city) params.set('city', item.city)
  if (item.price_min) params.set('price_min', item.price_min)
  if (item.price_max) params.set('price_max', item.price_max)
  return `/${item.kind === 'service' ? 'services' : 'products'}?${params}`
}

export default function SavedSearchesPage() {
  useDocumentTitle('Мои поиски')
  const toast = useToast()
  const { data, loading, error, reload, setData } = useAsync(() => savedSearchesApi.list(), [])

  async function remove(item) {
    try {
      await savedSearchesApi.remove(item.id)
      setData((page) => ({ ...page, results: page.results.filter((x) => x.id !== item.id) }))
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  return (
    <div className="page container narrow">
      <div className="page-head">
        <h1>Мои поиски</h1>
      </div>
      <p className="muted">Когда появится новое подходящее объявление, придёт уведомление 🔔.</p>

      {data.results.length === 0 ? (
        <EmptyState
          icon={BellRing}
          title="Сохранённых поисков нет"
          text="Найдите что-нибудь в каталоге, задайте фильтры и нажмите «Сохранить поиск»."
          action="Перейти к товарам"
          actionTo="/products"
        />
      ) : (
        <div className="stack">
          {data.results.map((item) => (
            <div key={item.id} className="saved-search">
              <Link to={searchUrl(item)} className="saved-search-main">
                <Search size={18} />
                <span>
                  <strong>{item.label}</strong>
                  <small>
                    {item.kind === 'service' ? 'Услуги' : 'Товары'} · с {formatDate(item.created_at)}
                  </small>
                </span>
              </Link>
              <Button size="sm" variant="ghost" icon={<Trash2 size={16} />} onClick={() => remove(item)} aria-label="Удалить поиск" />
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

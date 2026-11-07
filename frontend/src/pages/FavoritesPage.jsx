import { Heart } from 'lucide-react'
import ItemCard from '../components/cards/ItemCard'
import { EmptyState, ErrorState } from '../components/ui/Feedback'
import { ProductCardSkeleton } from '../components/cards/ProductCard'
import { favoritesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useFavorites } from '../context/FavoritesContext'
import { useQueryParams } from '../hooks/useQueryParams'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

const TABS = [
  { value: '', label: 'Всё' },
  { value: 'product', label: 'Товары' },
  { value: 'service', label: 'Услуги' },
  { value: 'post', label: 'Публикации' },
]

export default function FavoritesPage() {
  useDocumentTitle('Избранное')
  const { params, setParams } = useQueryParams()
  const type = params.type || ''
  const { isFavorite } = useFavorites()

  const { data, loading, error, reload } = useAsync(
    () => favoritesApi.list({ type: type || undefined, page_size: 100 }),
    [type]
  )

  // Убранное из избранного (сердечком на карточке) сразу пропадает со страницы
  const favorites = (data?.results || []).filter(
    (favorite) => favorite.item && isFavorite(favorite.content_type, favorite.object_id)
  )

  return (
    <div className="page container">
      <div className="page-head">
        <h1>Избранное</h1>
      </div>

      <div className="tabs" role="tablist">
        {TABS.map((tab) => (
          <button
            key={tab.value}
            role="tab"
            aria-selected={type === tab.value}
            className={`tab ${type === tab.value ? 'is-active' : ''}`}
            onClick={() => setParams({ type: tab.value })}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <div className="grid-products">
          {Array.from({ length: 4 }).map((_, index) => (
            <ProductCardSkeleton key={index} />
          ))}
        </div>
      ) : favorites.length === 0 ? (
        <EmptyState
          icon={Heart}
          title="Здесь пока пусто"
          text="Нажимайте на сердечко у товаров, услуг и публикаций — они сохранятся здесь."
          action="Смотреть товары"
          actionTo="/products"
        />
      ) : (
        <div className="grid-products">
          {favorites.map((favorite) => (
            <ItemCard key={favorite.id} type={favorite.content_type} item={favorite.item} />
          ))}
        </div>
      )}
    </div>
  )
}

import { Link } from 'react-router-dom'
import { BadgeCheck, Eye, Pencil, Plus, RotateCcw } from 'lucide-react'
import Button from '../components/ui/Button'
import ConfirmButton from '../components/ui/ConfirmButton'
import Photo from '../components/ui/Photo'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { postsApi, productsApi, servicesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useQueryParams } from '../hooks/useQueryParams'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage } from '../utils/errors'
import { formatDate, formatPrice } from '../utils/format'

const TABS = {
  // include_sold — свои проданные товары тоже показываем
  products: { label: 'Товары', api: productsApi, path: '/products', filter: 'owner', extra: { include_sold: 1 }, empty: 'Товаров пока нет' },
  services: { label: 'Услуги', api: servicesApi, path: '/services', filter: 'owner', empty: 'Услуг пока нет' },
  posts: { label: 'Публикации', api: postsApi, path: '/posts', filter: 'author', empty: 'Публикаций пока нет' },
}

function MyItem({ item, tab, onDeleted, onChanged }) {
  const toast = useToast()
  const price = formatPrice(item.price)

  async function remove() {
    try {
      await tab.api.remove(item.id)
      toast.success('Удалено')
      onDeleted(item.id)
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  async function toggleSold() {
    try {
      const updated = await tab.api.update(item.id, { is_sold: !item.is_sold })
      onChanged(updated)
      toast.success(updated.is_sold ? 'Отмечено как проданное' : 'Снова в продаже')
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <div className={`my-item ${item.is_sold ? 'is-sold' : ''}`}>
      <Photo src={item.image} alt="" ratio="1 / 1" />
      <div className="my-item-info">
        <Link to={`${tab.path}/${item.id}`}>{item.title}</Link>
        <div className="meta-row">
          {price && <span className="price" style={{ color: 'var(--ink)' }}>{price}</span>}
          {item.is_sold && <span className="badge sold-badge-inline sold-badge">Продано</span>}
          {item.category_name && <span>{item.category_name}</span>}
          <span>{formatDate(item.created_at)}</span>
        </div>
      </div>
      <div className="my-item-actions">
        <Button to={`${tab.path}/${item.id}`} size="sm" icon={<Eye size={16} />} aria-label="Открыть" />
        <Button to={`${tab.path}/${item.id}/edit`} size="sm" icon={<Pencil size={16} />}>
          Изменить
        </Button>
        {'is_sold' in item && (
          <Button size="sm" icon={item.is_sold ? <RotateCcw size={16} /> : <BadgeCheck size={16} />} onClick={toggleSold}>
            {item.is_sold ? 'В продажу' : 'Продано'}
          </Button>
        )}
        <ConfirmButton size="sm" onConfirm={remove} confirmText="Удалить?">
          Удалить
        </ConfirmButton>
      </div>
    </div>
  )
}

export default function MyListingsPage() {
  useDocumentTitle('Мои объявления')
  const { user } = useAuth()
  const { params, setParams } = useQueryParams()
  const defaultTab = user.profile.account_type === 'master' ? 'services' : user.profile.account_type === 'shop' ? 'products' : 'posts'
  const tabId = TABS[params.tab] ? params.tab : defaultTab
  const tab = TABS[tabId]

  const { data, loading, error, reload, setData } = useAsync(
    () => tab.api.list({ [tab.filter]: user.id, page_size: 100, ...tab.extra }),
    [tabId, user.id]
  )

  return (
    <div className="page container">
      <div className="page-head">
        <h1>Мои объявления</h1>
        <Button to="/new" variant="primary" icon={<Plus size={18} />}>
          Разместить
        </Button>
      </div>

      <div className="tabs" role="tablist">
        {Object.entries(TABS).map(([id, item]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tabId === id}
            className={`tab ${tabId === id ? 'is-active' : ''}`}
            onClick={() => setParams({ tab: id })}
          >
            {item.label}
            {tabId === id && data && <span className="tab-count">{data.count}</span>}
          </button>
        ))}
      </div>

      {loading ? (
        <PageLoader />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : data.results.length === 0 ? (
        <EmptyState
          title={tab.empty}
          action="Разместить"
          actionTo={`${tab.path}/new`}
        />
      ) : (
        <div className="stack">
          {data.results.map((item) => (
            <MyItem
              key={item.id}
              item={item}
              tab={tab}
              onDeleted={(id) => setData((page) => ({ ...page, count: page.count - 1, results: page.results.filter((x) => x.id !== id) }))}
              onChanged={(updated) => setData((page) => ({ ...page, results: page.results.map((x) => (x.id === updated.id ? updated : x)) }))}
            />
          ))}
        </div>
      )}
    </div>
  )
}

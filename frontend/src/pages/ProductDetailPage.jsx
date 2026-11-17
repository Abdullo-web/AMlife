import { Link, useNavigate, useParams } from 'react-router-dom'
import { BadgeCheck, CalendarDays, ChevronRight, Eye, MapPin, MessageCircle, Pencil, RotateCcw, Trash2 } from 'lucide-react'
import Button from '../components/ui/Button'
import ConfirmButton from '../components/ui/ConfirmButton'
import FavoriteButton from '../components/cards/FavoriteButton'
import ProductCard from '../components/cards/ProductCard'
import SellerCard from '../components/SellerCard'
import Gallery from '../components/Gallery'
import ListingSocial from '../components/ListingSocial'
import ReportButton from '../components/ReportButton'
import { Alert, ErrorState, PageLoader } from '../components/ui/Feedback'
import { productsApi, profilesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useStartChat } from '../hooks/useStartChat'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useViewCount } from '../hooks/useViewCount'
import { errorMessage } from '../utils/errors'
import { formatDate, formatPrice, plural } from '../utils/format'

// Похожие по фото (нейросеть CLIP) в той же категории
function SimilarProducts({ product }) {
  const { data } = useAsync(() => productsApi.similar(product.id, 4), [product.id])
  if (!data?.length) return null
  return (
    <section className="section">
      <div className="section-head">
        <h2>Похожие товары</h2>
        <Link to={`/products?category=${product.category}`}>Все в «{product.category_name}»</Link>
      </div>
      <div className="grid-products">
        {data.map((item) => (
          <ProductCard key={item.id} product={item} />
        ))}
      </div>
    </section>
  )
}

function MoreProducts({ title, params, excludeId, link }) {
  const { data } = useAsync(() => productsApi.list({ ...params, page_size: 5 }), [JSON.stringify(params)])
  const items = (data?.results || []).filter((item) => item.id !== excludeId).slice(0, 4)
  if (!items.length) return null

  return (
    <section className="section">
      <div className="section-head">
        <h2>{title}</h2>
        <Link to={link}>Смотреть все</Link>
      </div>
      <div className="grid-products">
        {items.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    </section>
  )
}

export default function ProductDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { startChat, starting } = useStartChat()

  const { data: product, loading, error, reload, setData } = useAsync(() => productsApi.get(id), [id])
  const { data: seller } = useAsync(
    () => (product ? profilesApi.byUser(product.owner_id) : null),
    [product?.owner_id]
  )
  useDocumentTitle(product?.title)
  const views = useViewCount(productsApi, product)

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  const isOwner = user?.id === product.owner_id
  const canManage = isOwner || user?.is_staff

  async function toggleSold() {
    try {
      const updated = await productsApi.update(product.id, { is_sold: !product.is_sold })
      setData(updated)
      toast.success(updated.is_sold ? 'Отмечено как проданное — товар скрыт из каталога' : 'Товар снова в продаже')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  async function remove() {
    try {
      await productsApi.remove(product.id)
      toast.success('Товар удалён')
      navigate('/my')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <div className="page container">
      <nav className="breadcrumbs" aria-label="Навигация">
        <Link to="/products">Товары</Link>
        <ChevronRight size={14} />
        <Link to={`/products?category=${product.category}`}>{product.category_name}</Link>
      </nav>

      <div className="detail-layout">
        <div>
          <Gallery main={product.image} images={product.images} alt={product.title} ratio="1 / 1" />
          <section className="section">
            <h2 className="detail-section-title">Описание</h2>
            <p className="detail-description">{product.description}</p>
          </section>
          <ListingSocial kind="products" id={product.id} ownerId={product.owner_id} />
        </div>

        <aside className="sticky">
          <div className="panel detail-summary">
            {product.is_sold && <span className="badge sold-badge sold-badge-inline">Продано</span>}
            <h1>{product.title}</h1>
            <span className="price detail-price">{formatPrice(product.price)}</span>
            {product.is_sold && !isOwner && <Alert type="warning">Этот товар уже продан.</Alert>}

            <div className="meta-row">
              <span>
                <MapPin size={15} /> {product.city}
              </span>
              <span>
                <CalendarDays size={15} /> {formatDate(product.created_at)}
              </span>
              {views !== null && (
                <span title="Просмотры">
                  <Eye size={15} /> {views} {plural(views, 'просмотр', 'просмотра', 'просмотров')}
                </span>
              )}
            </div>

            {isOwner ? (
              <div className="detail-owner-actions">
                <Button to={`/products/${product.id}/edit`} variant="primary" icon={<Pencil size={18} />}>
                  Редактировать
                </Button>
                <Button
                  icon={product.is_sold ? <RotateCcw size={18} /> : <BadgeCheck size={18} />}
                  onClick={toggleSold}
                >
                  {product.is_sold ? 'Вернуть в продажу' : 'Отметить проданным'}
                </Button>
                <ConfirmButton onConfirm={remove}>
                  <Trash2 size={18} /> Удалить
                </ConfirmButton>
              </div>
            ) : (
              <div className="detail-actions">
                <Button
                  variant="primary"
                  size="lg"
                  icon={<MessageCircle size={20} />}
                  loading={starting}
                  onClick={() => startChat(product.owner_id)}
                >
                  Написать продавцу
                </Button>
                <FavoriteButton type="product" id={product.id} withText className="btn-lg" />
                <ReportButton type="product" id={product.id} />
              </div>
            )}

            {canManage && !isOwner && (
              <ConfirmButton onConfirm={remove} size="sm">
                Удалить как администратор
              </ConfirmButton>
            )}

            <hr style={{ border: 0, borderTop: '1px solid var(--line)', margin: 0 }} />
            <SellerCard profile={seller} />
          </div>
        </aside>
      </div>

      <MoreProducts
        title="Ещё у продавца"
        params={{ owner: product.owner_id }}
        excludeId={product.id}
        link={`/products?owner=${product.owner_id}`}
      />
      <SimilarProducts product={product} />
    </div>
  )
}

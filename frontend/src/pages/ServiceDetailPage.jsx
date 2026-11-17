import { Link, useNavigate, useParams } from 'react-router-dom'
import { CalendarDays, ChevronRight, Eye, MapPin, MessageCircle, Pencil, Trash2 } from 'lucide-react'
import Button from '../components/ui/Button'
import ConfirmButton from '../components/ui/ConfirmButton'
import FavoriteButton from '../components/cards/FavoriteButton'
import ServiceCard from '../components/cards/ServiceCard'
import SellerCard from '../components/SellerCard'
import Gallery from '../components/Gallery'
import ListingSocial from '../components/ListingSocial'
import ReportButton from '../components/ReportButton'
import BookingWidget from '../components/BookingWidget'
import Reviews from '../components/Reviews'
import { ErrorState, PageLoader } from '../components/ui/Feedback'
import { profilesApi, servicesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useStartChat } from '../hooks/useStartChat'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useViewCount } from '../hooks/useViewCount'
import { errorMessage } from '../utils/errors'
import { formatDate, formatPrice, plural } from '../utils/format'

function OtherServices({ ownerId, excludeId }) {
  const { data } = useAsync(() => servicesApi.list({ owner: ownerId, page_size: 4 }), [ownerId])
  const items = (data?.results || []).filter((item) => item.id !== excludeId).slice(0, 3)
  if (!items.length) return null

  return (
    <section className="section">
      <div className="section-head">
        <h2>Другие услуги мастера</h2>
      </div>
      <div className="grid-services">
        {items.map((service) => (
          <ServiceCard key={service.id} service={service} />
        ))}
      </div>
    </section>
  )
}

export default function ServiceDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { startChat, starting } = useStartChat()

  const { data: service, loading, error, reload } = useAsync(() => servicesApi.get(id), [id])
  const { data: master } = useAsync(
    () => (service ? profilesApi.byUser(service.owner_id) : null),
    [service?.owner_id]
  )
  useDocumentTitle(service?.title)
  const views = useViewCount(servicesApi, service)

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  const isOwner = user?.id === service.owner_id
  const price = formatPrice(service.price)

  async function remove() {
    try {
      await servicesApi.remove(service.id)
      toast.success('Услуга удалена')
      navigate('/my?tab=services')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <div className="page container">
      <nav className="breadcrumbs" aria-label="Навигация">
        <Link to="/services">Услуги</Link>
        <ChevronRight size={14} />
        <Link to={`/services?category=${service.category}`}>{service.category_name}</Link>
      </nav>

      <div className="detail-layout">
        <div>
          <div className="detail-summary" style={{ marginBottom: 'var(--space-6)' }}>
            <h1>{service.title}</h1>
            <div className="meta-row">
              <span>
                <MapPin size={15} /> {service.city}
              </span>
              <span>
                <CalendarDays size={15} /> На площадке с {formatDate(service.created_at)}
              </span>
              {views !== null && (
                <span title="Просмотры">
                  <Eye size={15} /> {views} {plural(views, 'просмотр', 'просмотра', 'просмотров')}
                </span>
              )}
            </div>
          </div>

          {service.image && <Gallery main={service.image} images={service.images} alt={service.title} ratio="16 / 10" />}

          <section className="section">
            <h2 className="detail-section-title">Об услуге</h2>
            <p className="detail-description">{service.description}</p>
          </section>
          <ListingSocial kind="services" id={service.id} ownerId={service.owner_id} />

          {master && (
            <section className="section">
              <h2 className="detail-section-title">Отзывы о мастере</h2>
              <Reviews profileId={master.id} ownerUserId={service.owner_id} />
            </section>
          )}
        </div>

        <aside className="sticky">
          <div className="panel detail-summary">
            <div>
              <span className="muted text-sm">Стоимость</span>
              <div className="price detail-price">{price ? `от ${price}` : 'По договорённости'}</div>
            </div>

            {isOwner ? (
              <div className="detail-owner-actions">
                <Button to={`/services/${service.id}/edit`} variant="primary" icon={<Pencil size={18} />}>
                  Редактировать
                </Button>
                <ConfirmButton onConfirm={remove}>
                  <Trash2 size={18} /> Удалить
                </ConfirmButton>
              </div>
            ) : (
              <div className="detail-actions">
                <BookingWidget masterId={service.owner_id} serviceId={service.id} />
                <Button
                  size="lg"
                  icon={<MessageCircle size={20} />}
                  loading={starting}
                  onClick={() => startChat(service.owner_id)}
                >
                  Связаться с мастером
                </Button>
                <FavoriteButton type="service" id={service.id} withText className="btn-lg" />
                <ReportButton type="service" id={service.id} />
              </div>
            )}

            <hr style={{ border: 0, borderTop: '1px solid var(--line)', margin: 0 }} />
            <SellerCard profile={master} title="Мастер" />
          </div>
        </aside>
      </div>

      <OtherServices ownerId={service.owner_id} excludeId={service.id} />
    </div>
  )
}

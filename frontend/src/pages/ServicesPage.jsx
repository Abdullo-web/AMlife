import { Link } from 'react-router-dom'
import { Star, Wrench } from 'lucide-react'
import ServiceCard, { ServiceCardSkeleton } from '../components/cards/ServiceCard'
import ListingFilters from '../components/ListingFilters'
import ResultsToolbar from '../components/ResultsToolbar'
import Pagination from '../components/ui/Pagination'
import Avatar from '../components/ui/Avatar'
import { EmptyState, ErrorState } from '../components/ui/Feedback'
import { profilesApi, servicesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useListing } from '../hooks/useListing'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import './ServicesPage.css'

// Лента мастеров над списком услуг
function MastersStrip() {
  const { data } = useAsync(() => profilesApi.list({ account_type: 'master', page_size: 12 }), [])
  const masters = data?.results || []
  if (!masters.length) return null

  return (
    <div className="masters">
      <h2 className="masters-title">Мастера</h2>
      <div className="masters-row">
        {masters.map((master) => (
          <Link key={master.id} to={`/users/${master.id}`} className="master-chip">
            <Avatar src={master.avatar} name={master.full_name} size={56} />
            <strong>{master.full_name}</strong>
            {master.rating ? (
              <span className="rating">
                <Star size={13} fill="currentColor" /> {master.rating}
              </span>
            ) : (
              <span className="muted text-sm">{master.city}</span>
            )}
          </Link>
        ))}
      </div>
    </div>
  )
}

export default function ServicesPage() {
  useDocumentTitle('Услуги')
  const { items, count, loading, error, reload, params, setParams, page } = useListing(servicesApi)
  const hasFilters = Object.keys(params).some((key) => key !== 'page' && key !== 'ordering')

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>Услуги мастеров</h1>
          {params.search && <p>По запросу «{params.search}»</p>}
        </div>
      </div>

      {!hasFilters && page === 1 && <MastersStrip />}

      <div className="catalog-layout">
        <ListingFilters params={params} setParams={setParams} countKey="services_count" />

        <div>
          <ResultsToolbar
            count={count}
            loading={loading}
            params={params}
            setParams={setParams}
            words={['услуга', 'услуги', 'услуг']}
            kind="service"
          />

          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : loading ? (
            <div className="grid-services services-grid">
              {Array.from({ length: 6 }).map((_, index) => (
                <ServiceCardSkeleton key={index} />
              ))}
            </div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={Wrench}
              title={hasFilters ? 'Ничего не нашлось' : 'Услуг пока нет'}
              text={hasFilters ? 'Попробуйте убрать часть фильтров.' : 'Вы мастер? Расскажите о своих услугах.'}
              action={hasFilters ? 'Сбросить фильтры' : 'Предложить услугу'}
              actionTo={hasFilters ? '/services' : '/services/new'}
            />
          ) : (
            <div className="grid-services services-grid">
              {items.map((service) => (
                <ServiceCard key={service.id} service={service} />
              ))}
            </div>
          )}

          <Pagination page={page} count={count} onChange={(next) => setParams({ page: next })} />
        </div>
      </div>
    </div>
  )
}

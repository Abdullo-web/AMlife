import { Link } from 'react-router-dom'
import { MapPin, UserRound } from 'lucide-react'
import Photo from '../ui/Photo'
import FavoriteButton from './FavoriteButton'
import { formatPrice } from '../../utils/format'
import './cards.css'

export default function ServiceCard({ service }) {
  const price = formatPrice(service.price)

  return (
    <Link to={`/services/${service.id}`} className="service-card">
      <Photo src={service.image} alt={service.title} ratio="1 / 1" className="service-card-photo" />

      <div className="service-card-body">
        {service.category_name && <span className="badge">{service.category_name}</span>}
        <h3 className="service-card-title">{service.title}</h3>

        <div className="meta-row">
          {service.owner && (
            <span>
              <UserRound size={14} /> {service.owner}
            </span>
          )}
          {service.city && (
            <span>
              <MapPin size={14} /> {service.city}
            </span>
          )}
        </div>

        <div className="service-card-footer">
          {price ? (
            <span className="price">от {price}</span>
          ) : (
            <span className="price price-muted">Цена по договорённости</span>
          )}
          <FavoriteButton type="service" id={service.id} className="card-fav-inline" />
        </div>
      </div>
    </Link>
  )
}

export function ServiceCardSkeleton() {
  return (
    <div className="service-card" aria-hidden="true">
      <div className="skeleton service-card-photo" style={{ aspectRatio: '1 / 1' }} />
      <div className="service-card-body">
        <div className="skeleton" style={{ height: 20, width: 90 }} />
        <div className="skeleton" style={{ height: 18, width: '80%' }} />
        <div className="skeleton" style={{ height: 14, width: '55%' }} />
      </div>
    </div>
  )
}

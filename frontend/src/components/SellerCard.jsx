import { Link } from 'react-router-dom'
import { MapPin, Star } from 'lucide-react'
import Avatar from './ui/Avatar'
import VerifiedBadge from './ui/VerifiedBadge'
import { ACCOUNT_TYPES } from '../config'
import { plural } from '../utils/format'

// Короткая карточка продавца или мастера со ссылкой на профиль
export default function SellerCard({ profile, title = 'Продавец' }) {
  if (!profile) return null

  return (
    <div className="seller-card">
      <span className="muted text-sm">{title}</span>
      <Link to={`/users/${profile.id}`} className="seller-head">
        <Avatar src={profile.avatar} name={profile.full_name} size={52} />
        <span>
          <strong>
            {profile.full_name} {profile.is_verified && <VerifiedBadge size={16} />}
          </strong>
          <small>{ACCOUNT_TYPES[profile.account_type]?.label}</small>
        </span>
      </Link>

      <div className="seller-stats">
        {profile.rating ? (
          <span className="badge badge-warm">
            <Star size={13} fill="currentColor" /> {profile.rating}
            <span style={{ fontWeight: 500 }}>
              {' '}
              {profile.reviews_count} {plural(profile.reviews_count, 'отзыв', 'отзыва', 'отзывов')}
            </span>
          </span>
        ) : (
          <span className="badge badge-neutral">Пока без отзывов</span>
        )}
        {profile.city && (
          <span className="badge badge-neutral">
            <MapPin size={13} /> {profile.city}
          </span>
        )}
      </div>
    </div>
  )
}

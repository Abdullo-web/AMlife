import { Link } from 'react-router-dom'
import { MapPin } from 'lucide-react'
import Photo from '../ui/Photo'
import FavoriteButton from './FavoriteButton'
import { formatPrice } from '../../utils/format'
import './cards.css'

export default function ProductCard({ product }) {
  return (
    <Link to={`/products/${product.id}`} className={`product-card ${product.is_sold ? 'is-sold' : ''}`}>
      <div className="product-card-media">
        {product.is_sold && <span className="badge sold-badge">Продано</span>}
        <Photo src={product.image} alt={product.title} ratio="1 / 1" />
        <FavoriteButton type="product" id={product.id} className="card-fav" />
      </div>

      <div className="product-card-body">
        <span className="price product-card-price">{formatPrice(product.price)}</span>
        <h3 className="product-card-title">{product.title}</h3>
        <div className="product-card-meta">
          {product.category_name && <span>{product.category_name}</span>}
          {product.city && (
            <span>
              <MapPin size={13} /> {product.city}
            </span>
          )}
        </div>
      </div>
    </Link>
  )
}

export function ProductCardSkeleton() {
  return (
    <div className="product-card" aria-hidden="true">
      <div className="skeleton" style={{ aspectRatio: '1 / 1', borderRadius: 'var(--radius-lg)' }} />
      <div className="product-card-body">
        <div className="skeleton" style={{ height: 20, width: '45%' }} />
        <div className="skeleton" style={{ height: 16, width: '85%', marginTop: 8 }} />
        <div className="skeleton" style={{ height: 14, width: '60%', marginTop: 8 }} />
      </div>
    </div>
  )
}

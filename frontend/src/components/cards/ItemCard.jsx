import { Link } from 'react-router-dom'
import { MapPin } from 'lucide-react'
import Photo from '../ui/Photo'
import FavoriteButton from './FavoriteButton'
import { formatPrice } from '../../utils/format'
import './cards.css'

export const ITEM_TYPES = {
  product: { label: 'Товар', path: '/products' },
  service: { label: 'Услуга', path: '/services' },
  post: { label: 'Публикация', path: '/posts' },
}

/*
  Карточка любого объекта, когда известны только id, title, price, city, image
  (избранное, поиск по фото). type: product | service | post.
*/
export default function ItemCard({ type, item, children }) {
  const info = ITEM_TYPES[type]
  const price = formatPrice(item.price)

  return (
    <Link to={`${info.path}/${item.id}`} className="product-card">
      <div className="product-card-media">
        <span className="badge result-type">{info.label}</span>
        <Photo src={item.image} alt={item.title} ratio="1 / 1" />
        <FavoriteButton type={type} id={item.id} className="card-fav" />
      </div>
      <div className="product-card-body">
        {price && <span className="price product-card-price">{price}</span>}
        <h3 className="product-card-title">{item.title}</h3>
        {item.city && (
          <div className="product-card-meta">
            <span>
              <MapPin size={13} /> {item.city}
            </span>
          </div>
        )}
        {children}
      </div>
    </Link>
  )
}

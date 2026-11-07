import { Heart } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useFavorites } from '../../context/FavoritesContext'

// type: 'product' | 'service' | 'post'
export default function FavoriteButton({ type, id, className = '', withText = false }) {
  const { isAuthenticated } = useAuth()
  const { isFavorite, toggle } = useFavorites()
  const navigate = useNavigate()
  const active = isFavorite(type, id)

  function handleClick(event) {
    // Кнопка лежит внутри ссылки-карточки — не переходим по ней
    event.preventDefault()
    event.stopPropagation()

    if (!isAuthenticated) {
      navigate('/login', { state: { from: window.location.pathname } })
      return
    }
    toggle(type, id)
  }

  return (
    <button
      type="button"
      className={`fav-button ${active ? 'is-active' : ''} ${withText ? 'btn' : ''} ${className}`}
      aria-pressed={active}
      aria-label={active ? 'Убрать из избранного' : 'В избранное'}
      onClick={handleClick}
    >
      <Heart size={withText ? 18 : 19} fill={active ? 'currentColor' : 'none'} />
      {withText && (active ? 'В избранном' : 'В избранное')}
    </button>
  )
}

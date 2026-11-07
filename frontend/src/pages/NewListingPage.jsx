import { Link } from 'react-router-dom'
import { Newspaper, Package, Wrench } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

const OPTIONS = [
  { to: '/products/new', icon: Package, title: 'Товар', text: 'Продать вещь или товар магазина', needs: 'shop' },
  { to: '/services/new', icon: Wrench, title: 'Услугу', text: 'Предложить работу мастера', needs: 'master' },
  { to: '/posts/new', icon: Newspaper, title: 'Публикацию', text: 'Рассказать о работе, новинках или поделиться советом' },
]

// Выбор, что разместить (особенно удобно с телефона — кнопка "+" внизу)
export default function NewListingPage() {
  useDocumentTitle('Разместить')
  const { user } = useAuth()
  const accountType = user.profile.account_type

  return (
    <div className="page container">
      <div className="narrow">
        <div className="page-head">
          <h1>Что разместим?</h1>
        </div>
        <div className="choice-grid">
          {OPTIONS.map(({ to, icon: Icon, title, text, needs }) => (
            <Link key={to} to={to} className={`choice choice-link ${needs === accountType ? 'is-active' : ''}`}>
              <Icon size={24} />
              <strong>{title}</strong>
              <span>{text}</span>
              {needs && needs !== accountType && !user.is_staff && (
                <span className="badge badge-neutral" style={{ justifySelf: 'start', marginTop: 6 }}>
                  Нужен аккаунт «{needs === 'shop' ? 'Магазин' : 'Мастер'}»
                </span>
              )}
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}

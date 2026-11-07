import { Link } from 'react-router-dom'
import Logo from './Logo'
import { APP_CITY, APP_NAME } from '../../config'
import './Footer.css'

const COLUMNS = [
  {
    title: 'Покупателям',
    links: [
      { to: '/categories', label: 'Каталог' },
      { to: '/products', label: 'Товары' },
      { to: '/services', label: 'Услуги мастеров' },
      { to: '/search/image', label: 'Поиск по фото' },
    ],
  },
  {
    title: 'Продавцам',
    links: [
      { to: '/products/new', label: 'Разместить товар' },
      { to: '/services/new', label: 'Предложить услугу' },
      { to: '/my', label: 'Мои объявления' },
      { to: '/profile/edit', label: 'Профиль магазина или мастера' },
    ],
  },
  {
    title: 'Сообщество',
    links: [
      { to: '/posts', label: 'Лента' },
      { to: '/posts/new', label: 'Новая публикация' },
      { to: '/messages', label: 'Сообщения' },
      { to: '/favorites', label: 'Избранное' },
    ],
  },
]

export default function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-top">
          <div className="footer-brand">
            <Logo light />
            <p>Товары магазинов, услуги мастеров и объявления соседей — в одном месте.</p>
          </div>

          {COLUMNS.map((column) => (
            <nav key={column.title} className="footer-column" aria-label={column.title}>
              <h3>{column.title}</h3>
              {column.links.map((link) => (
                <Link key={link.to} to={link.to}>
                  {link.label}
                </Link>
              ))}
            </nav>
          ))}
        </div>

        <div className="footer-bottom">
          <span>
            © {new Date().getFullYear()} {APP_NAME}
          </span>
          <span>{APP_CITY}, Таджикистан</span>
        </div>
      </div>
    </footer>
  )
}

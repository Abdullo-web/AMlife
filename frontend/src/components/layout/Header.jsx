import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell, BellRing, CalendarDays, Heart, MessageCircle, Plus, Menu, X, Package, Wrench, Newspaper, User,
  LayoutGrid, LogOut, Settings, Home,
} from 'lucide-react'
import Logo from './Logo'
import SearchBox from './SearchBox'
import Avatar from '../ui/Avatar'
import Button from '../ui/Button'
import { useAuth } from '../../context/AuthContext'
import { useUnreadMessages } from '../../hooks/useUnreadMessages'
import { useUnreadNotifications } from '../../hooks/useUnreadNotifications'
import './Header.css'

const NAV = [
  { to: '/categories', label: 'Каталог' },
  { to: '/products', label: 'Товары' },
  { to: '/services', label: 'Услуги' },
  { to: '/posts', label: 'Лента' },
]

const CREATE = [
  { to: '/products/new', label: 'Товар', hint: 'Для магазинов', icon: Package },
  { to: '/services/new', label: 'Услугу', hint: 'Для мастеров', icon: Wrench },
  { to: '/posts/new', label: 'Публикацию', hint: 'Для всех', icon: Newspaper },
]

// Закрывает выпадающее меню при клике мимо и при смене страницы
function useDropdown() {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const location = useLocation()

  useEffect(() => setOpen(false), [location.pathname])

  useEffect(() => {
    if (!open) return undefined
    const close = (event) => {
      if (!ref.current?.contains(event.target)) setOpen(false)
    }
    const onKey = (event) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return { open, setOpen, ref }
}

function CreateMenu() {
  const { open, setOpen, ref } = useDropdown()

  return (
    <div className="dropdown" ref={ref}>
      <Button variant="primary" icon={<Plus size={18} />} aria-expanded={open} onClick={() => setOpen(!open)}>
        Разместить
      </Button>
      {open && (
        <div className="dropdown-menu dropdown-menu-right">
          {CREATE.map(({ to, label, hint, icon: Icon }) => (
            <Link key={to} to={to} className="dropdown-item">
              <Icon size={18} />
              <span>
                {label}
                <small>{hint}</small>
              </span>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

function UserMenu({ user, onLogout }) {
  const { open, setOpen, ref } = useDropdown()
  const profile = user.profile

  return (
    <div className="dropdown" ref={ref}>
      <button className="user-button" aria-expanded={open} aria-label="Меню профиля" onClick={() => setOpen(!open)}>
        <Avatar src={profile?.avatar} name={profile?.full_name || user.username} size={36} />
      </button>
      {open && (
        <div className="dropdown-menu dropdown-menu-right">
          <div className="dropdown-head">
            <strong>{profile?.full_name || user.username}</strong>
            <span>@{user.username}</span>
          </div>
          <Link to="/profile" className="dropdown-item">
            <User size={18} /> Мой профиль
          </Link>
          <Link to="/my" className="dropdown-item">
            <LayoutGrid size={18} /> Мои объявления
          </Link>
          <Link to="/favorites" className="dropdown-item">
            <Heart size={18} /> Избранное
          </Link>
          <Link to="/saved-searches" className="dropdown-item">
            <BellRing size={18} /> Мои поиски
          </Link>
          <Link to="/bookings" className="dropdown-item">
            <CalendarDays size={18} /> Записи
          </Link>
          <Link to="/profile/edit" className="dropdown-item">
            <Settings size={18} /> Настройки профиля
          </Link>
          <button className="dropdown-item" onClick={onLogout}>
            <LogOut size={18} /> Выйти
          </button>
        </div>
      )}
    </div>
  )
}

function IconLink({ to, label, icon: Icon, count }) {
  return (
    <NavLink to={to} className="icon-link" aria-label={count ? `${label}: ${count} новых` : label} title={label}>
      <Icon size={21} />
      {count > 0 && <span className="icon-badge">{count > 99 ? '99+' : count}</span>}
    </NavLink>
  )
}

function MobileMenu({ open, onClose, user, onLogout }) {
  const location = useLocation()

  useEffect(() => {
    onClose()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname])

  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : ''
    return () => {
      document.body.style.overflow = ''
    }
  }, [open])

  return (
    <div className={`drawer ${open ? 'is-open' : ''}`} aria-hidden={!open}>
      <div className="drawer-backdrop" onClick={onClose} />
      <nav className="drawer-panel" aria-label="Меню">
        <div className="drawer-top">
          <Logo />
          <button className="icon-link" aria-label="Закрыть меню" onClick={onClose}>
            <X size={22} />
          </button>
        </div>

        {user ? (
          <Link to="/profile" className="drawer-user">
            <Avatar src={user.profile?.avatar} name={user.profile?.full_name || user.username} size={44} />
            <span>
              <strong>{user.profile?.full_name || user.username}</strong>
              <small>Мой профиль</small>
            </span>
          </Link>
        ) : (
          <div className="drawer-auth">
            <Button to="/login" block>Войти</Button>
            <Button to="/register" variant="primary" block>Регистрация</Button>
          </div>
        )}

        <div className="drawer-group">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} className="drawer-link">
              {item.label}
            </NavLink>
          ))}
          <NavLink to="/search/image" className="drawer-link">
            Поиск по фото
          </NavLink>
        </div>

        {user && (
          <div className="drawer-group">
            <NavLink to="/my" className="drawer-link">Мои объявления</NavLink>
            <NavLink to="/favorites" className="drawer-link">Избранное</NavLink>
            <NavLink to="/saved-searches" className="drawer-link">Мои поиски</NavLink>
            <NavLink to="/bookings" className="drawer-link">Записи</NavLink>
            <NavLink to="/profile/edit" className="drawer-link">Настройки профиля</NavLink>
            <button className="drawer-link" onClick={onLogout}>Выйти</button>
          </div>
        )}

        <div className="drawer-group">
          <span className="drawer-caption">Разместить</span>
          {CREATE.map(({ to, label, icon: Icon }) => (
            <Link key={to} to={to} className="drawer-link">
              <Icon size={18} /> {label}
            </Link>
          ))}
        </div>
      </nav>
    </div>
  )
}

function TabBar({ user, unread }) {
  return (
    <nav className="tabbar" aria-label="Основное меню">
      <NavLink to="/" end className="tabbar-item">
        <Home size={22} />
        <span>Главная</span>
      </NavLink>
      <NavLink to="/categories" className="tabbar-item">
        <LayoutGrid size={22} />
        <span>Каталог</span>
      </NavLink>
      <NavLink to="/new" className="tabbar-item tabbar-create" aria-label="Разместить объявление">
        <span className="tabbar-plus">
          <Plus size={24} />
        </span>
      </NavLink>
      <NavLink to="/messages" className="tabbar-item">
        <span className="tabbar-icon">
          <MessageCircle size={22} />
          {unread > 0 && <span className="icon-badge">{unread > 99 ? '99+' : unread}</span>}
        </span>
        <span>Сообщения</span>
      </NavLink>
      <NavLink to={user ? '/profile' : '/login'} className="tabbar-item">
        <User size={22} />
        <span>{user ? 'Профиль' : 'Войти'}</span>
      </NavLink>
    </nav>
  )
}

export default function Header() {
  const { user, checking, logout } = useAuth()
  const unread = useUnreadMessages()
  const notifications = useUnreadNotifications()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)

  async function handleLogout() {
    await logout()
    navigate('/')
  }

  return (
    <>
      <header className="header">
        <div className="container header-inner">
          <button className="icon-link header-burger" aria-label="Открыть меню" onClick={() => setMenuOpen(true)}>
            <Menu size={22} />
          </button>

          <Logo />

          <nav className="header-nav" aria-label="Разделы">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} className="header-nav-link">
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="header-search">
            <SearchBox />
          </div>

          <div className="header-actions">
            {user && <IconLink to="/notifications" label="Уведомления" icon={Bell} count={notifications} />}
            {user && <IconLink to="/favorites" label="Избранное" icon={Heart} />}
            {user && (
              <span className="header-desktop-only">
                <IconLink to="/messages" label="Сообщения" icon={MessageCircle} count={unread} />
              </span>
            )}

            {!checking && !user && (
              <div className="header-auth">
                <Button to="/login" variant="ghost">Войти</Button>
                <Button to="/register">Регистрация</Button>
              </div>
            )}

            {user && (
              <span className="header-desktop-only">
                <UserMenu user={user} onLogout={handleLogout} />
              </span>
            )}
            <div className="header-create">
              <CreateMenu />
            </div>
          </div>
        </div>

        <div className="container header-mobile-search">
          <SearchBox />
        </div>
      </header>

      <MobileMenu open={menuOpen} onClose={() => setMenuOpen(false)} user={user} onLogout={handleLogout} />
      <TabBar user={user} unread={unread} />
    </>
  )
}

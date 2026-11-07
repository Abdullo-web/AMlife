import { Outlet } from 'react-router-dom'
import Logo from '../components/layout/Logo'
import { OrnamentField } from '../components/ui/Ornament'
import './AuthLayout.css'

// Вход и регистрация: форма слева, орнамент справа (на телефоне — только форма)
export default function AuthLayout() {
  return (
    <div className="auth-layout">
      <div className="auth-main">
        <div className="auth-top">
          <Logo />
        </div>
        <div className="auth-content">
          <Outlet />
        </div>
      </div>

      <div className="auth-art" aria-hidden="true">
        <OrnamentField className="auth-ornament" />
        <p>Товары магазинов и услуги мастеров Душанбе</p>
      </div>
    </div>
  )
}

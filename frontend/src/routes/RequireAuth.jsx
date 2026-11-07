import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { PageLoader } from '../components/ui/Feedback'

// Страница только для вошедших. Гостя отправляем на вход и потом возвращаем обратно.
export default function RequireAuth({ children }) {
  const { isAuthenticated, checking } = useAuth()
  const location = useLocation()

  if (checking) return <PageLoader />

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  return children
}

import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { notificationsApi } from '../api'
import { useAuth } from '../context/AuthContext'

/*
  Число непрочитанных уведомлений для колокольчика в шапке.
  Обновляется при смене страницы и раз в 30 секунд.
  Страница уведомлений после «прочитать» шлёт событие amlife:notifications-read.
*/
export function useUnreadNotifications() {
  const { isAuthenticated } = useAuth()
  const location = useLocation()
  const [count, setCount] = useState(0)

  useEffect(() => {
    if (!isAuthenticated) {
      setCount(0)
      return undefined
    }
    const load = () =>
      notificationsApi
        .unreadCount()
        .then((result) => setCount(result.count))
        .catch(() => {})

    load()
    const timer = setInterval(load, 30000)
    window.addEventListener('amlife:notifications-read', load)
    return () => {
      clearInterval(timer)
      window.removeEventListener('amlife:notifications-read', load)
    }
  }, [isAuthenticated, location.pathname])

  return count
}

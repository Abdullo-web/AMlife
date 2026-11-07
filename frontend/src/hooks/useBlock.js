import { useEffect, useState } from 'react'
import { moderationApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

// Блокировка пользователя: состояние и переключение (для профиля и чата)
export function useBlock(userId) {
  const { user } = useAuth()
  const toast = useToast()
  const [status, setStatus] = useState({ blocked_by_me: false, blocked_me: false })
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!user || !userId || user.id === userId) return
    moderationApi.blockStatus(userId).then(setStatus).catch(() => {})
  }, [user, userId])

  async function toggle() {
    setBusy(true)
    try {
      if (status.blocked_by_me) {
        await moderationApi.unblock(userId)
        toast.success('Пользователь разблокирован')
      } else {
        await moderationApi.block(userId)
        toast.success('Пользователь заблокирован: он не сможет писать вам и подписываться')
      }
      setStatus((current) => ({ ...current, blocked_by_me: !current.blocked_by_me }))
      return true
    } catch (error) {
      toast.error(errorMessage(error))
      return false
    } finally {
      setBusy(false)
    }
  }

  return { ...status, toggle, busy }
}

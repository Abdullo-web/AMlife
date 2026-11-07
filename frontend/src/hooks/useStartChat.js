import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { chatApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

// Открывает переписку с пользователем (создаёт, если её ещё не было)
export function useStartChat() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [starting, setStarting] = useState(false)

  async function startChat(userId) {
    if (!user) {
      navigate('/login', { state: { from: window.location.pathname } })
      return
    }
    setStarting(true)
    try {
      const conversation = await chatApi.start(userId)
      navigate(`/messages/${conversation.id}`)
    } catch (error) {
      toast.error(errorMessage(error))
    } finally {
      setStarting(false)
    }
  }

  return { startChat, starting }
}

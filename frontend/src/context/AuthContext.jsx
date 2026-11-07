import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { authApi } from '../api'
import { refreshAccess, tokens } from '../api/client'
import { useToast } from './ToastContext'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const toast = useToast()
  const [user, setUser] = useState(null)
  // Пока проверяем, есть ли сессия, не показываем "Войти" — иначе мигнёт
  const [checking, setChecking] = useState(true)

  const refreshUser = useCallback(async () => {
    if (!tokens.access) {
      setUser(null)
      return null
    }
    try {
      const me = await authApi.me()
      setUser(me)
      return me
    } catch {
      tokens.clear()
      setUser(null)
      return null
    }
  }, [])

  // После перезагрузки страницы: новый access по refresh-cookie → текущий пользователь
  useEffect(() => {
    if (!tokens.mayHaveSession) {
      setChecking(false)
      return
    }
    refreshAccess()
      .then(refreshUser)
      .catch(() => setUser(null))
      .finally(() => setChecking(false))
  }, [refreshUser])

  // Текущий пользователь без лишних перерисовок — нужен в обработчике ниже
  const userRef = useRef(null)
  useEffect(() => {
    userRef.current = user
  }, [user])

  // client.js сообщает, что refresh-токен истёк или отозван.
  // Если одновременно упали несколько запросов, событие придёт несколько раз —
  // сообщение показываем один раз.
  useEffect(() => {
    const onExpired = () => {
      if (!userRef.current) return
      userRef.current = null
      setUser(null)
      toast.error('Сессия истекла. Войдите снова.')
    }
    window.addEventListener('amlife:session-expired', onExpired)
    return () => window.removeEventListener('amlife:session-expired', onExpired)
  }, [toast])

  const login = useCallback(
    async (username, password) => {
      const data = await authApi.login({ username, password })
      tokens.setAccess(data.access)
      return refreshUser()
    },
    [refreshUser]
  )

  const register = useCallback(
    async (values) => {
      await authApi.register(values)
      return login(values.username, values.password)
    },
    [login]
  )

  const logout = useCallback(async () => {
    try {
      // Сервер отзывает refresh-токен и удаляет cookie
      await authApi.logout()
    } catch {
      // Даже если сервер недоступен — на этом устройстве выходим
    }
    tokens.clear()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, checking, isAuthenticated: Boolean(user), login, register, logout, refreshUser, setUser }),
    [user, checking, login, register, logout, refreshUser]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}

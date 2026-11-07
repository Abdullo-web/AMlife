import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { favoritesApi } from '../api'
import { useAuth } from './AuthContext'
import { useToast } from './ToastContext'
import { errorMessage } from '../utils/errors'

/*
  Хранит, что у пользователя в избранном: { 'product:7': <id записи избранного> }.
  Нужен, чтобы на любой карточке сердечко сразу было закрашено,
  и чтобы удалить запись (API удаляет по id записи, а не товара).
*/
const FavoritesContext = createContext(null)

const keyOf = (type, id) => `${type}:${id}`

export function FavoritesProvider({ children }) {
  const { isAuthenticated } = useAuth()
  const toast = useToast()
  const [items, setItems] = useState({})

  useEffect(() => {
    if (!isAuthenticated) {
      setItems({})
      return
    }
    favoritesApi
      .list({ page_size: 100 })
      .then((page) => {
        const map = {}
        page.results.forEach((fav) => {
          map[keyOf(fav.content_type, fav.object_id)] = fav.id
        })
        setItems(map)
      })
      .catch(() => {})
  }, [isAuthenticated])

  const isFavorite = useCallback((type, id) => Boolean(items[keyOf(type, id)]), [items])

  const toggle = useCallback(
    async (type, id) => {
      const key = keyOf(type, id)
      const favoriteId = items[key]

      try {
        if (favoriteId) {
          setItems(({ [key]: _removed, ...rest }) => rest)
          await favoritesApi.remove(favoriteId)
          toast.success('Убрано из избранного')
        } else {
          const created = await favoritesApi.add(type, id)
          setItems((map) => ({ ...map, [key]: created.id }))
          toast.success('Добавлено в избранное')
        }
      } catch (error) {
        // Возвращаем как было
        setItems((map) => (favoriteId ? { ...map, [key]: favoriteId } : map))
        toast.error(errorMessage(error))
      }
    },
    [items, toast]
  )

  const value = useMemo(() => ({ isFavorite, toggle }), [isFavorite, toggle])

  return <FavoritesContext.Provider value={value}>{children}</FavoritesContext.Provider>
}

export function useFavorites() {
  return useContext(FavoritesContext)
}

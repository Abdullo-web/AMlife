import { useEffect, useState } from 'react'

/*
  Засчитывает просмотр карточки товара или услуги и возвращает число просмотров.
  Сервер сам не считает повторные просмотры (раз в час) и просмотры владельца.
*/
export function useViewCount(api, item) {
  const [views, setViews] = useState(null)

  useEffect(() => {
    if (!item?.id) return undefined
    let cancelled = false
    setViews(item.views_count ?? null)
    api
      .view(item.id)
      .then((result) => !cancelled && setViews(result.views_count))
      .catch(() => {})
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item?.id])

  return views
}

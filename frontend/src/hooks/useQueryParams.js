import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

/*
  Параметры списка живут в адресе страницы: /products?category=2&page=3.
  const { params, setParams } = useQueryParams()
  setParams({ city: 'Dushanbe' })  — меняет фильтр и возвращает на 1-ю страницу
*/
export function useQueryParams() {
  const [searchParams, setSearchParams] = useSearchParams()

  const params = useMemo(() => Object.fromEntries(searchParams.entries()), [searchParams])

  const setParams = useCallback(
    (changes) => {
      setSearchParams((current) => {
        const next = new URLSearchParams(current)
        Object.entries(changes).forEach(([key, value]) => {
          if (value === '' || value === null || value === undefined) next.delete(key)
          else next.set(key, value)
        })
        if (!('page' in changes)) next.delete('page')
        return next
      })
    },
    [setSearchParams]
  )

  return { params, setParams, page: Number(params.page) || 1 }
}

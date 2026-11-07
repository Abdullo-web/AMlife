import { useQueryParams } from './useQueryParams'
import { useAsync } from './useAsync'

const FILTER_KEYS = ['search', 'category', 'city', 'price_min', 'price_max', 'ordering', 'owner', 'author']

/*
  Список с фильтрами и страницами для товаров, услуг и постов.
  Параметры берутся из адреса страницы и отправляются в API как есть.
*/
export function useListing(api) {
  const { params, setParams, page } = useQueryParams()

  const query = { page }
  FILTER_KEYS.forEach((key) => {
    if (params[key]) query[key] = params[key]
  })

  const result = useAsync(() => api.list(query), [JSON.stringify(query)])

  return {
    ...result,
    items: result.data?.results || [],
    count: result.data?.count || 0,
    params,
    setParams,
    page,
  }
}

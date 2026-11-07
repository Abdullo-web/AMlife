import api from './client'
import { crudApi, data } from './request'

// /api/products/ — фильтры: search, category, city, owner, price_min, price_max, ordering, page
export const productsApi = {
  ...crudApi('products'),
  // засчитать просмотр карточки -> { views_count }
  view: (id) => data(api.post(`/products/${id}/view/`)),
}

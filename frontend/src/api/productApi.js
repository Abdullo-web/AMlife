import api from './client'
import { crudApi, data, galleryApi } from './request'

// /api/products/ — фильтры: search, category, city, owner, price_min, price_max, ordering, page
export const productsApi = {
  ...crudApi('products'),
  ...galleryApi('products'),
  // засчитать просмотр карточки -> { views_count }
  // похожие по фото в той же категории
  similar: (id, limit = 4) => data(api.get(`/products/${id}/similar/`, { params: { limit } })),
  view: (id) => data(api.post(`/products/${id}/view/`)),
}

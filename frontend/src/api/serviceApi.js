import api from './client'
import { crudApi, data, galleryApi } from './request'

// /api/services/ — те же фильтры, что у товаров
export const servicesApi = {
  ...crudApi('services'),
  ...galleryApi('services'),
  // засчитать просмотр карточки -> { views_count }
  // похожие по фото в той же категории
  similar: (id, limit = 4) => data(api.get(`/services/${id}/similar/`, { params: { limit } })),
  view: (id) => data(api.post(`/services/${id}/view/`)),
}

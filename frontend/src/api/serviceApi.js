import api from './client'
import { crudApi, data } from './request'

// /api/services/ — те же фильтры, что у товаров
export const servicesApi = {
  ...crudApi('services'),
  // засчитать просмотр карточки -> { views_count }
  view: (id) => data(api.post(`/services/${id}/view/`)),
}

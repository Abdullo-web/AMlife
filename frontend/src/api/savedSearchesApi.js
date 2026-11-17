import api from './client'
import { data } from './request'

// Сохранённые поиски: новое подходящее объявление -> уведомление
export const savedSearchesApi = {
  list: () => data(api.get('/saved-searches/', { params: { page_size: 50 } })),
  create: (values) => data(api.post('/saved-searches/', values)),
  remove: (id) => api.delete(`/saved-searches/${id}/`),
}

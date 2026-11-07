import api from './client'
import { data } from './request'

// type: 'product' | 'service' | 'post'
export const favoritesApi = {
  list: (params) => data(api.get('/favorites/', { params })),
  add: (type, objectId) => data(api.post('/favorites/', { content_type: type, object_id: objectId })),
  remove: (id) => api.delete(`/favorites/${id}/`),
}

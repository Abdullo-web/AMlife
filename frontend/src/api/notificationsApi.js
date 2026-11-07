import api from './client'
import { data } from './request'

export const notificationsApi = {
  list: (params) => data(api.get('/notifications/', { params })),
  unreadCount: () => data(api.get('/notifications/unread-count/')), // -> { count }
  read: (id) => data(api.post(`/notifications/${id}/read/`)),
  readAll: () => data(api.post('/notifications/read-all/')),
}

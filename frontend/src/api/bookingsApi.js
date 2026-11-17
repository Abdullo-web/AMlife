import api from './client'
import { data } from './request'

// Запись к мастеру
export const bookingsApi = {
  settings: () => data(api.get('/booking/settings/')),
  saveSettings: (values) => data(api.put('/booking/settings/', values)),
  info: (masterId) => data(api.get(`/masters/${masterId}/booking/`)), // -> { enabled, slot_minutes, days_ahead, weekdays }
  slots: (masterId, date) => data(api.get(`/masters/${masterId}/slots/`, { params: { date } })),
  list: (params) => data(api.get('/bookings/', { params: { page_size: 100, ...params } })),
  create: (values) => data(api.post('/bookings/', values)),
  confirm: (id) => data(api.post(`/bookings/${id}/confirm/`)),
  cancel: (id) => data(api.post(`/bookings/${id}/cancel/`)),
  done: (id) => data(api.post(`/bookings/${id}/done/`)),
}

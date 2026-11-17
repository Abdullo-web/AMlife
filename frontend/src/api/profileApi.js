import api from './client'
import { data, payload } from './request'

export const profilesApi = {
  list: (params) => data(api.get('/profiles/', { params })),
  get: (id) => data(api.get(`/profiles/${id}/`)),
  // Профиль по ID пользователя (например, продавца товара по owner_id)
  byUser: (userId) =>
    data(api.get('/profiles/', { params: { user: userId } })).then((page) => page.results[0] || null),
  me: () => data(api.get('/profiles/me/')),
  updateMe: (values) => data(api.patch('/profiles/me/', payload(values))),
  // Статистика продавца за days дней (7, 30 или 90)
  stats: (days) => data(api.get('/profiles/me/stats/', { params: { days } })),
  // «Проверенный продавец»
  verification: () => data(api.get('/verification/')),
  sendVerification: (document, note) => {
    const form = new FormData()
    form.append('document', document)
    if (note) form.append('note', note)
    return data(api.post('/verification/', form))
  },
}

export const followsApi = {
  list: (params) => data(api.get('/follows/', { params })),
  follow: (userId) => data(api.post('/follows/', { following: userId })),
  unfollow: (id) => api.delete(`/follows/${id}/`),
}

export const reviewsApi = {
  list: (profileId, params) => data(api.get('/reviews/', { params: { profile: profileId, ...params } })),
  create: (values) => data(api.post('/reviews/', values)),
  remove: (id) => api.delete(`/reviews/${id}/`),
}

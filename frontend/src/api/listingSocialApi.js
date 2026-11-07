import api from './client'
import { data } from './request'

// Лайки и комментарии товаров и услуг. kind: 'products' или 'services'
export const listingSocialApi = (kind) => ({
  likes: (id) => data(api.get(`/${kind}/${id}/like/`)), // -> { likes_count, is_liked, comments_count }
  like: (id) => data(api.post(`/${kind}/${id}/like/`)),
  unlike: (id) => data(api.delete(`/${kind}/${id}/like/`)),
  comments: (id, params) => data(api.get(`/${kind}/${id}/comments/`, { params })),
  comment: (id, text) => data(api.post(`/${kind}/${id}/comments/`, { text })),
  removeComment: (commentId) => api.delete(`/listing-comments/${commentId}/`),
})

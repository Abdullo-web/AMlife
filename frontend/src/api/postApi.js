import api from './client'
import { crudApi, data } from './request'

// /api/posts/ — фильтры: search, author, ordering, page
export const postsApi = {
  ...crudApi('posts'),
  like: (id) => data(api.post(`/posts/${id}/like/`)),
  unlike: (id) => api.delete(`/posts/${id}/like/`),
}

export const commentsApi = {
  list: (postId, params) => data(api.get('/comments/', { params: { post: postId, ...params } })),
  create: (postId, text) => data(api.post('/comments/', { post: postId, text })),
  remove: (id) => api.delete(`/comments/${id}/`),
}

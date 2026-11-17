import api from './client'
import { data } from './request'

export const storiesApi = {
  list: () => data(api.get('/stories/')), // -> [{ author, stories: [...], has_unseen, is_mine }]
  create: (image, caption) => {
    const form = new FormData()
    form.append('image', image)
    if (caption) form.append('caption', caption)
    return data(api.post('/stories/', form))
  },
  remove: (id) => api.delete(`/stories/${id}/`),
  view: (id) => data(api.post(`/stories/${id}/view/`)),
  viewers: (id) => data(api.get(`/stories/${id}/viewers/`)),
}

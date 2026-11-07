import api from './client'
import { data } from './request'

export const imageSearchApi = {
  // Content-Type не задаём: браузер сам поставит multipart/form-data с boundary
  search: (file, type) => {
    const form = new FormData()
    form.append('image', file)
    if (type) form.append('type', type)
    return data(api.post('/search/image/', form))
  },
}

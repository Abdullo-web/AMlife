import api from './client'
import { data } from './request'

export const categoriesApi = {
  list: () => data(api.get('/categories/')), // без пагинации — обычный массив
}

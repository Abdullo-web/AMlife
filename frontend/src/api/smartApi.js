import api from './client'
import { data } from './request'

export const smartApi = {
  // За сколько продаются похожие: { count, scope, low, median, high } или null
  priceHint: (params) => data(api.get('/price-hint/', { params })),
  // «Вам может понравиться»: { source: personal | popular, results }
  recommendations: (limit = 8) => data(api.get('/recommendations/', { params: { limit } })),
}

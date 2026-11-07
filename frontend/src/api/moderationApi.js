import api from './client'
import { data } from './request'

export const moderationApi = {
  // type: product | service | post | comment | listing_comment | user
  report: (values) => data(api.post('/reports/', values)),
  blocks: () => data(api.get('/blocks/', { params: { page_size: 100 } })),
  block: (userId) => data(api.post('/blocks/', { user: userId })),
  unblock: (userId) => api.delete(`/blocks/${userId}/`),
  blockStatus: (userId) => data(api.get('/blocks/status/', { params: { user: userId } })), // -> { blocked_by_me, blocked_me }
}

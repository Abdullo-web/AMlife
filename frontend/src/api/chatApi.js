import api from './client'
import { data } from './request'

// REST-часть чата. Сообщения в реальном времени — hooks/useChatSocket.js
export const chatApi = {
  conversations: (params) => data(api.get('/chat/conversations/', { params })),
  conversation: (id) => data(api.get(`/chat/conversations/${id}/`)),
  start: (userId) => data(api.post('/chat/conversations/', { participants: [userId] })),
  messages: (conversationId, params) =>
    data(api.get('/chat/messages/', { params: { conversation: conversationId, ...params } })),
  send: (conversationId, text, clientId) =>
    data(api.post('/chat/messages/', { conversation: conversationId, text, client_id: clientId })),
  read: (conversationId) => api.post(`/chat/conversations/${conversationId}/read/`),
  // Фото или голосовое: kind = image | voice
  upload: (conversationId, kind, file, { text, duration, clientId } = {}) => {
    const form = new FormData()
    form.append('conversation', conversationId)
    form.append('kind', kind)
    form.append('file', file)
    if (text) form.append('text', text)
    if (duration) form.append('duration', duration)
    if (clientId) form.append('client_id', clientId)
    return data(api.post('/chat/messages/upload/', form))
  },
  ticket: () => data(api.post('/chat/ws-ticket/')), // одноразовый билет для WebSocket
}

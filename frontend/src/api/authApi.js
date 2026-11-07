import api from './client'
import { data } from './request'

// /api/accounts/ — регистрация, вход, выход, текущий пользователь
export const authApi = {
  register: (values) => data(api.post('/accounts/register/', values)),
  login: (values) => data(api.post('/accounts/login/', values)), // -> { access }, refresh в cookie
  logout: () => api.post('/accounts/logout/', {}),                // refresh берётся из cookie
  me: () => data(api.get('/accounts/me/')),
  updateMe: (values) => data(api.patch('/accounts/me/', values)),
  // Восстановление пароля: SMS с кодом, затем код + новый пароль
  requestPasswordReset: (phone) => data(api.post('/accounts/password-reset/', { phone })),
  confirmPasswordReset: (values) => data(api.post('/accounts/password-reset/confirm/', values)),
}

import axios from 'axios'
import { API_BASE_URL } from '../config'

/*
  Единый клиент для всех запросов к Django.

  Как хранятся токены:
  - access (живёт 30 минут) — только в памяти страницы, не в localStorage;
  - refresh (7 дней) — в HttpOnly cookie, её ставит и читает только сервер,
    JavaScript её не видит (защита от кражи через XSS).
  После перезагрузки страницы access берётся заново: POST /accounts/refresh/.
*/

let accessToken = null

// Флаг "на этом устройстве был вход" — не токен и не секрет.
// Нужен, чтобы гости при открытии сайта не делали лишний запрос refresh.
const SESSION_FLAG = 'amlife.session'

export const tokens = {
  get access() {
    return accessToken
  },
  get mayHaveSession() {
    return localStorage.getItem(SESSION_FLAG) === '1'
  },
  setAccess(value) {
    accessToken = value || null
    if (accessToken) localStorage.setItem(SESSION_FLAG, '1')
  },
  clear() {
    accessToken = null
    localStorage.removeItem(SESSION_FLAG)
  },
}

// Старые версии сайта хранили токены в localStorage — убираем их
localStorage.removeItem('amlife.access')
localStorage.removeItem('amlife.refresh')

// Заголовок просит Django положить refresh в cookie, а не в JSON
const COOKIE_MODE = { 'X-Refresh-Cookie': '1' }

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true, // чтобы браузер отправлял cookie с refresh
})

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  if (config.url?.startsWith('/accounts/')) {
    Object.assign(config.headers, COOKIE_MODE)
  }
  return config
})

/*
  Новый access по refresh-cookie. Если одновременно упали несколько запросов,
  все ждут одно обновление (а не отправляют по запросу каждый).
*/
let refreshing = null

export function refreshAccess() {
  if (!refreshing) {
    refreshing = axios
      .post(`${API_BASE_URL}/accounts/refresh/`, {}, { withCredentials: true, headers: COOKIE_MODE })
      .then(({ data }) => {
        tokens.setAccess(data.access)
        return data.access
      })
      .catch((error) => {
        tokens.clear()
        throw error
      })
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const status = error.response?.status
    // Запросы входа/обновления сами не повторяем — иначе бесконечный цикл
    const isAuthRequest = original?.url?.startsWith('/accounts/login') || original?.url?.startsWith('/accounts/refresh')

    if (status === 401 && original && !original._retry && !isAuthRequest && accessToken) {
      original._retry = true
      try {
        const access = await refreshAccess()
        original.headers.Authorization = `Bearer ${access}`
        return api(original)
      } catch {
        // refresh тоже истёк — пользователь выходит из аккаунта
        window.dispatchEvent(new Event('amlife:session-expired'))
      }
    }

    return Promise.reject(error)
  }
)

export default api

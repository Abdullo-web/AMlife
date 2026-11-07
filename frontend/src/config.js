// Название площадки — меняется только здесь
export const APP_NAME = 'AMlife'
export const APP_CITY = 'Душанбе'

/*
  Адрес API из .env (VITE_API_BASE_URL).
  По умолчанию '/api' — тот же сайт: при разработке Vite пересылает запросы в Django,
  на сервере это делает nginx. Так cookie с refresh-токеном работает без лишних настроек.
*/
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

/*
  Адрес WebSocket.
  1) VITE_WS_BASE_URL из .env, например wss://api.example.com (на сервере);
  2) иначе — из адреса API: https://api.example.com/api → wss://api.example.com;
  3) иначе — тот же сайт: ws:// при разработке, wss:// при HTTPS.
  wsUrl('/ws/chat/5/?ticket=...')
*/
const WS_BASE_URL = (import.meta.env.VITE_WS_BASE_URL || '').replace(/\/$/, '')

export function wsUrl(path) {
  if (WS_BASE_URL) return WS_BASE_URL + path

  if (/^https?:\/\//.test(API_BASE_URL)) {
    const { protocol, host } = new URL(API_BASE_URL)
    return `${protocol === 'https:' ? 'wss' : 'ws'}://${host}${path}`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${protocol}://${window.location.host}${path}`
}

export const ACCOUNT_TYPES = {
  customer: { label: 'Покупатель', hint: 'Покупаю и заказываю услуги' },
  shop: { label: 'Магазин', hint: 'Продаю товары' },
  master: { label: 'Мастер', hint: 'Оказываю услуги' },
}

export const MAX_IMAGE_MB = 5
export const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']

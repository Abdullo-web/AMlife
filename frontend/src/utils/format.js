const priceFormatter = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })

export function formatPrice(value) {
  if (value === null || value === undefined || value === '') return null
  return `${priceFormatter.format(Number(value))} сом.`
}

const dateFormatter = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long' })
const dateYearFormatter = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })
const timeFormatter = new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' })

export function formatDate(value) {
  if (!value) return ''
  const date = new Date(value)
  const sameYear = date.getFullYear() === new Date().getFullYear()
  return (sameYear ? dateFormatter : dateYearFormatter).format(date)
}

export function formatTime(value) {
  return value ? timeFormatter.format(new Date(value)) : ''
}

export function isSameDay(a, b) {
  const first = new Date(a)
  const second = new Date(b)
  return first.toDateString() === second.toDateString()
}

export function dayLabel(value) {
  const date = new Date(value)
  const today = new Date()
  const yesterday = new Date()
  yesterday.setDate(today.getDate() - 1)

  if (isSameDay(date, today)) return 'Сегодня'
  if (isSameDay(date, yesterday)) return 'Вчера'
  return formatDate(value)
}

// "5 минут назад", "вчера", "12 марта"
export function timeAgo(value) {
  if (!value) return ''
  const seconds = Math.round((Date.now() - new Date(value).getTime()) / 1000)

  if (seconds < 60) return 'только что'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} ${plural(minutes, 'минуту', 'минуты', 'минут')} назад`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} ${plural(hours, 'час', 'часа', 'часов')} назад`
  if (hours < 48) return 'вчера'
  return formatDate(value)
}

// plural(5, 'товар', 'товара', 'товаров') -> 'товаров'
export function plural(count, one, few, many) {
  const mod10 = count % 10
  const mod100 = count % 100
  if (mod10 === 1 && mod100 !== 11) return one
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few
  return many
}

export function initials(name = '') {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

// ----- Телефон Таджикистана: +992 и 9 цифр -----

export const PHONE_PREFIX = '+992'
export const PHONE_DIGITS = 9

// Из того, что ввели или вставили, — только 9 цифр номера (без кода страны)
export function phoneDigits(text) {
  let digits = String(text || '').replace(/\D/g, '')
  if (digits.length > PHONE_DIGITS && digits.startsWith('992')) digits = digits.slice(3)
  return digits.slice(0, PHONE_DIGITS)
}

// '900123456' -> '900 12 34 56' (по мере ввода)
export function formatPhoneLocal(digits) {
  const d = phoneDigits(digits)
  return [d.slice(0, 3), d.slice(3, 5), d.slice(5, 7), d.slice(7, 9)].filter(Boolean).join(' ')
}

// '+992900123456' -> '+992 900 12 34 56'
export function formatPhone(phone) {
  if (!phone) return ''
  const digits = phoneDigits(phone)
  return digits.length === PHONE_DIGITS ? `${PHONE_PREFIX} ${formatPhoneLocal(digits)}` : phone
}

// Поле входа «имя пользователя или телефон».
// Начали с буквы — это имя, не трогаем. Начали с цифры или «+» — это телефон:
// сначала +992, потом не больше 9 цифр: '900123456' -> '+992 900 12 34 56'.
export function formatLoginInput(raw) {
  const text = String(raw || '')
  const trimmed = text.trim()
  if (!trimmed) return ''

  if (!/^[\d+\s()-]+$/.test(trimmed)) {
    // В поле уже стоял +992, а человек начал печатать имя — +992 убираем.
    // Имя без учёта регистра: показываем маленькими буквами, как оно хранится
    return text.replace(/^\+992\s*/, '').replace(/^@/, '').toLowerCase()
  }

  const digits = trimmed.replace(/\D/g, '')

  // Человек сам набирает «+992»: пока это только «+», «+9», «+99», «+992» — оставляем как есть
  if (trimmed.startsWith('+') && digits.length <= 3 && '992'.startsWith(digits)) return trimmed

  // Код страны уже стоит в начале — убираем его, остаётся номер
  const local = trimmed.startsWith('+') || (digits.startsWith('992') && digits.length > PHONE_DIGITS)
    ? digits.replace(/^992/, '')
    : digits

  return `${PHONE_PREFIX} ${formatPhoneLocal(local.slice(0, PHONE_DIGITS))}`
}

// ----- Имя пользователя как в Instagram -----

export const USERNAME_MAX = 30

// Что набрали -> только маленькие латинские буквы, цифры, точка и _ (@ отрезаем)
export function cleanUsername(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/[^a-z0-9._]/g, '')
    .slice(0, USERNAME_MAX)
}

// Текст ошибки или '' — те же правила, что на сервере (accounts/models.py)
export function usernameError(name) {
  if (!name) return 'Придумайте имя пользователя'
  if (!/[a-z]/.test(name)) return 'Нужна хотя бы одна буква: из цифр — это вход по телефону'
  if (name.startsWith('.') || name.endsWith('.')) return 'Точка не может стоять в начале или в конце'
  if (name.includes('..')) return 'Две точки подряд нельзя'
  return ''
}

/*
  Ошибки DRF приходят так:
    {"price": ["Убедитесь, что это значение больше либо равно 0."]}
    {"detail": "У вас недостаточно прав..."}
    {"non_field_errors": ["Уже в избранном"]}

  Пользователю показываем только короткий текст на русском —
  никаких traceback и HTML-страниц ошибок Django.
*/

function first(value) {
  if (Array.isArray(value)) return first(value[0])
  if (value && typeof value === 'object') return first(Object.values(value)[0])
  return value ? String(value) : ''
}

// Ошибки по полям формы: { price: 'текст', title: 'текст' }
export function fieldErrors(error) {
  const body = error?.response?.data
  if (!body || typeof body !== 'object' || Array.isArray(body)) return {}

  const result = {}
  Object.entries(body).forEach(([key, value]) => {
    if (!['detail', 'non_field_errors', 'error', 'code', 'messages'].includes(key)) {
      result[key] = first(value)
    }
  })
  return result
}

const STATUS_MESSAGES = {
  401: 'Войдите в аккаунт, чтобы продолжить.',
  403: 'Недостаточно прав для этого действия.',
  404: 'Не найдено. Возможно, это удалили.',
  413: 'Файл слишком большой.',
  429: 'Слишком много запросов. Подождите немного.',
  503: 'Сервис временно недоступен. Попробуйте чуть позже.',
}

// Общий текст ошибки для показа над формой или в уведомлении
export function errorMessage(error, fallback = 'Что-то пошло не так. Попробуйте ещё раз.') {
  if (!error) return ''
  if (!error.response) return 'Нет связи с сервером. Проверьте интернет и запущен ли backend.'

  const { status, data: body } = error.response

  if (status >= 500 && status !== 503) return 'Ошибка на сервере. Попробуйте позже.'

  // Только JSON-ответы DRF: HTML-страницы ошибок не показываем
  if (body && typeof body === 'object') {
    const text = first(body.detail || body.error || body.non_field_errors)
    // Технические английские сообщения Django заменяем понятным текстом
    if (text && !/^(No \w+ matches|Not found|Authentication credentials|Given token)/i.test(text)) {
      return text
    }
  }

  return STATUS_MESSAGES[status] || fallback
}

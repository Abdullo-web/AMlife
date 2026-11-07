import api from './client'

// Ответ сервера без обёртки axios: data(api.get(...)) -> JSON
export const data = (request) => request.then((response) => response.data)

// Фото есть — отправляем FormData (браузер сам поставит multipart и boundary),
// фото нет — обычный JSON
export function payload(values) {
  const hasFile = Object.values(values).some((value) => value instanceof File)
  if (!hasFile) return values

  const form = new FormData()
  Object.entries(values).forEach(([key, value]) => {
    if (value === undefined) return
    // null отправляем пустой строкой: DRF превратит её в null (например, цена услуги)
    form.append(key, value === null ? '' : value)
  })
  return form
}

// Типовой набор запросов для товаров, услуг и постов
export function crudApi(path) {
  return {
    list: (params) => data(api.get(`/${path}/`, { params })),
    get: (id) => data(api.get(`/${path}/${id}/`)),
    create: (values) => data(api.post(`/${path}/`, payload(values))),
    update: (id, values) => data(api.patch(`/${path}/${id}/`, payload(values))),
    remove: (id) => api.delete(`/${path}/${id}/`),
  }
}

// Дополнительные фото товара или услуги (галерея)
export function galleryApi(path) {
  return {
    addImages: (id, files) => {
      const form = new FormData()
      files.forEach((file) => form.append('images', file))
      return data(api.post(`/${path}/${id}/images/`, form)) // -> [{ id, image }]
    },
    removeImage: (id, imageId) => api.delete(`/${path}/${id}/images/${imageId}/`),
  }
}

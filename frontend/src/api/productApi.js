import { crudApi } from './request'

// /api/products/ — фильтры: search, category, city, owner, price_min, price_max, ordering, page
export const productsApi = crudApi('products')

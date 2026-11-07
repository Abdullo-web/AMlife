import { useParams } from 'react-router-dom'
import ListingForm from '../components/ListingForm'
import { productsApi } from '../api'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

const PRODUCT = {
  api: productsApi,
  path: '/products',
  accountType: 'shop',
  notAllowed: 'Товары размещают аккаунты типа «Магазин».',
  priceLabel: 'Цена',
  priceRequired: true,
  titlePlaceholder: 'Например, холодильник Samsung, 2 камеры',
  descriptionPlaceholder: 'Состояние, характеристики, комплектация, доставка',
  submitText: 'Опубликовать товар',
  createdText: 'Товар опубликован',
}

export default function CreateProductPage() {
  const { id } = useParams()
  useDocumentTitle(id ? 'Изменить товар' : 'Новый товар')

  return (
    <div className="page container form-page">
      <div className="narrow">
        <div className="page-head">
          <h1>{id ? 'Изменить товар' : 'Новый товар'}</h1>
        </div>
        <ListingForm kind={PRODUCT} />
      </div>
    </div>
  )
}

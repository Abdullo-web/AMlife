import { useParams } from 'react-router-dom'
import ListingForm from '../components/ListingForm'
import { servicesApi } from '../api'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

const SERVICE = {
  api: servicesApi,
  path: '/services',
  accountType: 'master',
  notAllowed: 'Услуги размещают аккаунты типа «Мастер».',
  priceLabel: 'Цена от',
  priceRequired: false,
  titlePlaceholder: 'Например, ремонт стиральных машин на дому',
  descriptionPlaceholder: 'Что делаете, опыт, гарантия, в какие районы выезжаете',
  submitText: 'Опубликовать услугу',
  createdText: 'Услуга опубликована',
}

export default function CreateServicePage() {
  const { id } = useParams()
  useDocumentTitle(id ? 'Изменить услугу' : 'Новая услуга')

  return (
    <div className="page container form-page">
      <div className="narrow">
        <div className="page-head">
          <h1>{id ? 'Изменить услугу' : 'Новая услуга'}</h1>
        </div>
        <ListingForm kind={SERVICE} />
      </div>
    </div>
  )
}

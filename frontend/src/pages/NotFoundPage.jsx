import Button from '../components/ui/Button'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function NotFoundPage() {
  useDocumentTitle('Страница не найдена')

  return (
    <div className="page container">
      <div className="not-found">
        <span className="not-found-code" aria-hidden="true">404</span>
        <h1>Такой страницы нет</h1>
        <p>Возможно, ссылка устарела или в адресе опечатка.</p>
        <div className="not-found-actions">
          <Button to="/" variant="primary">
            На главную
          </Button>
          <Button to="/products">Смотреть товары</Button>
        </div>
      </div>
    </div>
  )
}

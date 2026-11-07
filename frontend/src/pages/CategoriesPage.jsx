import { Link } from 'react-router-dom'
import { ChevronRight, LayoutGrid } from 'lucide-react'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { categoriesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function CategoriesPage() {
  useDocumentTitle('Каталог')
  const { data: categories, loading, error, reload } = useAsync(() => categoriesApi.list(), [])

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>Каталог</h1>
          <p>Выберите категорию — покажем товары и услуги в ней</p>
        </div>
      </div>

      {loading ? (
        <PageLoader />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !categories.length ? (
        // Создавать категории может только администратор (через /admin/)
        <EmptyState
          icon={LayoutGrid}
          title="Категорий пока нет"
          text="Категории добавляет администратор площадки."
        />
      ) : (
        <div className="categories-grid">
          {categories.map((category) => (
            <section key={category.id} className="category-card">
              <h2>{category.name}</h2>
              <div className="category-card-links">
                <Link to={`/products?category=${category.id}`}>
                  Товары
                  <span>
                    {category.products_count} <ChevronRight size={14} style={{ verticalAlign: -2 }} />
                  </span>
                </Link>
                <Link to={`/services?category=${category.id}`}>
                  Услуги
                  <span>
                    {category.services_count} <ChevronRight size={14} style={{ verticalAlign: -2 }} />
                  </span>
                </Link>
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  )
}

import { PackageSearch } from 'lucide-react'
import ProductCard, { ProductCardSkeleton } from '../components/cards/ProductCard'
import ListingFilters from '../components/ListingFilters'
import ResultsToolbar from '../components/ResultsToolbar'
import Pagination from '../components/ui/Pagination'
import { EmptyState, ErrorState } from '../components/ui/Feedback'
import { productsApi } from '../api'
import { useListing } from '../hooks/useListing'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function ProductsPage() {
  useDocumentTitle('Товары')
  const { items, count, loading, error, reload, params, setParams, page } = useListing(productsApi)
  const hasFilters = Object.keys(params).some((key) => key !== 'page' && key !== 'ordering')

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>Товары</h1>
          {params.search && <p>По запросу «{params.search}»</p>}
        </div>
      </div>

      <div className="catalog-layout">
        <ListingFilters params={params} setParams={setParams} countKey="products_count" />

        <div>
          <ResultsToolbar
            count={count}
            loading={loading}
            params={params}
            setParams={setParams}
            words={['товар', 'товара', 'товаров']}
            kind="product"
          />

          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : loading ? (
            <div className="grid-products">
              {Array.from({ length: 8 }).map((_, index) => (
                <ProductCardSkeleton key={index} />
              ))}
            </div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={PackageSearch}
              title={hasFilters ? 'Ничего не нашлось' : 'Товаров пока нет'}
              text={hasFilters ? 'Попробуйте убрать часть фильтров или изменить запрос.' : 'Станьте первым продавцом на площадке.'}
              action={hasFilters ? 'Сбросить фильтры' : 'Разместить товар'}
              actionTo={hasFilters ? '/products' : '/products/new'}
            />
          ) : (
            <div className="grid-products">
              {items.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>
          )}

          <Pagination page={page} count={count} onChange={(next) => setParams({ page: next })} />
        </div>
      </div>
    </div>
  )
}

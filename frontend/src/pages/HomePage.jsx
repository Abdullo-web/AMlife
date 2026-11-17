import { Link } from 'react-router-dom'
import { Camera, PackageOpen } from 'lucide-react'
import SearchBox from '../components/layout/SearchBox'
import ProductCard, { ProductCardSkeleton } from '../components/cards/ProductCard'
import ServiceCard, { ServiceCardSkeleton } from '../components/cards/ServiceCard'
import PostCard from '../components/cards/PostCard'
import Button from '../components/ui/Button'
import Photo from '../components/ui/Photo'
import { EmptyState } from '../components/ui/Feedback'
import { OrnamentField } from '../components/ui/Ornament'
import StoriesBar from '../components/StoriesBar'
import { useAuth } from '../context/AuthContext'
import { categoriesApi, postsApi, productsApi, servicesApi, smartApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { plural } from '../utils/format'

// «Вам может понравиться» — только если есть история просмотров (иначе это те же «Популярное»)
function ForYou() {
  const { user } = useAuth()
  const { data } = useAsync(() => (user ? smartApi.recommendations(8) : null), [user?.id])
  if (!data || data.source !== 'personal' || !data.results.length) return null
  return (
    <section className="section container">
      <div className="section-head">
        <h2>Вам может понравиться</h2>
      </div>
      <div className="grid-products">
        {data.results.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    </section>
  )
}

// Главная: популярные (по просмотрам) и самые новые объявления
function useHomeData() {
  const categories = useAsync(() => categoriesApi.list(), [])
  const popular = useAsync(() => productsApi.list({ ordering: '-views_count', page_size: 8 }), [])
  const products = useAsync(() => productsApi.list({ page_size: 8 }), [])
  const services = useAsync(() => servicesApi.list({ page_size: 6 }), [])
  const posts = useAsync(() => postsApi.list({ page_size: 3 }), [])
  return { categories, popular, products, services, posts }
}

function Hero({ categories }) {
  const quick = (categories || [])
    .filter((category) => category.products_count + category.services_count > 0)
    .slice(0, 5)

  return (
    <section className="section hero container">
      <div className="hero-panel">
        <OrnamentField className="hero-ornament" />
        <div className="hero-content">
          <h1>Вещи и мастера Душанбе рядом с вами</h1>
          <SearchBox size="lg" />
          {quick.length > 0 && (
            <nav className="hero-quick" aria-label="Популярные категории">
              {quick.map((category) => (
                <Link key={category.id} to={`/products?category=${category.id}`}>
                  {category.name}
                </Link>
              ))}
            </nav>
          )}
        </div>
      </div>
    </section>
  )
}

function CategoriesStrip({ categories }) {
  if (!categories?.length) return null

  return (
    <section className="section container">
      <div className="section-head">
        <h2>Категории</h2>
        <Link to="/categories">Все категории</Link>
      </div>
      <div className="category-strip">
        {categories.map((category) => {
          const total = category.products_count + category.services_count
          return (
            <Link key={category.id} to={`/products?category=${category.id}`} className="category-tile">
              <strong>{category.name}</strong>
              <span>
                {total} {plural(total, 'объявление', 'объявления', 'объявлений')}
              </span>
            </Link>
          )
        })}
      </div>
    </section>
  )
}

function PhotoSearchPromo({ products }) {
  const withImages = (products || []).filter((product) => product.image).slice(0, 3)

  return (
    <section className="section container">
      <div className="photo-promo">
        <div className="photo-promo-text">
          <h2>Не знаете, как это называется?</h2>
          <p>Загрузите фото — покажем похожие товары, услуги и публикации.</p>
          <Button to="/search/image" variant="primary" size="lg" icon={<Camera size={20} />}>
            Искать по фото
          </Button>
        </div>
        <div className="photo-promo-visual" aria-hidden="true">
          <div className="photo-promo-frame">
            {withImages.length === 3 ? (
              withImages.map((product) => <Photo key={product.id} src={product.image} ratio="1 / 1" />)
            ) : (
              <>
                <Photo ratio="1 / 1" />
                <Photo ratio="1 / 1" />
                <Photo ratio="1 / 1" />
              </>
            )}
            <span className="photo-promo-scan" />
          </div>
        </div>
      </div>
    </section>
  )
}

export default function HomePage() {
  useDocumentTitle(null)
  const { categories, popular, products, services, posts } = useHomeData()

  const productList = products.data?.results || []
  const serviceList = services.data?.results || []
  const postList = posts.data?.results || []
  const siteIsEmpty = !products.loading && !services.loading && !productList.length && !serviceList.length

  return (
    <div className="page" style={{ paddingTop: 0 }}>
      <StoriesBar />
      <Hero categories={categories.data} />
      <CategoriesStrip categories={categories.data} />

      <ForYou />

      {(popular.data?.results || []).some((product) => product.views_count > 0) && (
        <section className="section container">
          <div className="section-head">
            <h2>Популярное</h2>
            <Link to="/products?ordering=-views_count">Все популярные</Link>
          </div>
          <div className="grid-products">
            {popular.data.results.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </section>
      )}

      <section className="section container">
        <div className="section-head">
          <h2>Новые товары</h2>
          <Link to="/products">Все товары</Link>
        </div>
        {products.loading ? (
          <div className="grid-products">
            {Array.from({ length: 4 }).map((_, index) => (
              <ProductCardSkeleton key={index} />
            ))}
          </div>
        ) : siteIsEmpty ? (
          <EmptyState
            icon={PackageOpen}
            title="Объявлений пока нет"
            text="Разместите первый товар или услугу — их сразу увидят покупатели."
            action="Разместить объявление"
            actionTo="/new"
          />
        ) : (
          <div className="grid-products">
            {productList.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </section>

      <PhotoSearchPromo products={productList} />

      {(services.loading || serviceList.length > 0) && (
        <section className="section container">
          <div className="section-head">
            <h2>Услуги мастеров</h2>
            <Link to="/services">Все услуги</Link>
          </div>
          <div className="grid-services">
            {services.loading
              ? Array.from({ length: 3 }).map((_, index) => <ServiceCardSkeleton key={index} />)
              : serviceList.map((service) => <ServiceCard key={service.id} service={service} />)}
          </div>
        </section>
      )}

      {postList.length > 0 && (
        <section className="section container">
          <div className="section-head">
            <h2>Лента</h2>
            <Link to="/posts">Все публикации</Link>
          </div>
          <div className="grid-posts">
            {postList.map((post) => (
              <PostCard key={post.id} post={post} />
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

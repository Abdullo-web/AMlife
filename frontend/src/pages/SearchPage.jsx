import { Link, useSearchParams } from 'react-router-dom'
import { Camera, SearchX } from 'lucide-react'
import Avatar from '../components/ui/Avatar'
import VerifiedBadge from '../components/ui/VerifiedBadge'
import ProductCard, { ProductCardSkeleton } from '../components/cards/ProductCard'
import ServiceCard from '../components/cards/ServiceCard'
import PostCard from '../components/cards/PostCard'
import Button from '../components/ui/Button'
import { EmptyState } from '../components/ui/Feedback'
import { postsApi, productsApi, profilesApi, servicesApi } from '../api'
import { ACCOUNT_TYPES } from '../config'
import { useAsync } from '../hooks/useAsync'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { plural } from '../utils/format'

// Один запрос — четыре раздела: люди, товары, услуги, публикации
export default function SearchPage() {
  const [searchParams] = useSearchParams()
  const query = (searchParams.get('q') || '').trim()
  useDocumentTitle(query ? `«${query}»` : 'Поиск')

  const { data, loading } = useAsync(async () => {
    if (!query) return null
    const [people, products, services, posts] = await Promise.all([
      // «@user1» и «user1» — одно и то же
      profilesApi.list({ search: query.replace(/^@/, ''), page_size: 12 }),
      productsApi.list({ search: query, page_size: 8 }),
      servicesApi.list({ search: query, page_size: 4 }),
      postsApi.list({ search: query, page_size: 3 }),
    ])
    return { people, products, services, posts }
  }, [query])

  const listings = data ? data.products.count + data.services.count + data.posts.count : 0
  const total = data ? listings + data.people.count : 0
  const link = (path) => `${path}?search=${encodeURIComponent(query)}`

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>{query ? `«${query}»` : 'Поиск'}</h1>
          {data && (
            <p>
              Найдено: {data.people.count} {plural(data.people.count, 'человек', 'человека', 'человек')},{' '}
              {listings} {plural(listings, 'объявление', 'объявления', 'объявлений')}
            </p>
          )}
        </div>
        <Button to="/search/image" icon={<Camera size={18} />}>
          Искать по фото
        </Button>
      </div>

      {!query ? (
        <EmptyState icon={SearchX} title="Введите запрос" text="Например: холодильник, сантехник, ремонт телефона." />
      ) : loading ? (
        <div className="grid-products">
          {Array.from({ length: 4 }).map((_, index) => (
            <ProductCardSkeleton key={index} />
          ))}
        </div>
      ) : total === 0 ? (
        <EmptyState
          icon={SearchX}
          title="Ничего не нашлось"
          text="Проверьте написание или попробуйте найти по фото."
          action="Искать по фото"
          actionTo="/search/image"
        />
      ) : (
        <>
          {data.people.count > 0 && (
            <section className="section">
              <div className="section-head">
                <h2>
                  Люди <span className="muted">{data.people.count}</span>
                </h2>
              </div>
              <div className="people-grid">
                {data.people.results.map((profile) => (
                  <Link key={profile.id} to={`/users/${profile.id}`} className="person-card">
                    <Avatar src={profile.avatar} name={profile.full_name || profile.username} size={56} />
                    <span>
                      <strong>
                        @{profile.username} {profile.is_verified && <VerifiedBadge size={14} />}
                      </strong>
                      <small>{profile.full_name}</small>
                      {profile.account_type !== 'customer' && (
                        <span className="badge badge-neutral">{ACCOUNT_TYPES[profile.account_type]?.label}</span>
                      )}
                    </span>
                  </Link>
                ))}
              </div>
            </section>
          )}

          {data.products.count > 0 && (
            <section className="section">
              <div className="section-head">
                <h2>
                  Товары <span className="muted">{data.products.count}</span>
                </h2>
                {data.products.count > 8 && <Link to={link('/products')}>Все товары</Link>}
              </div>
              <div className="grid-products">
                {data.products.results.map((product) => (
                  <ProductCard key={product.id} product={product} />
                ))}
              </div>
            </section>
          )}

          {data.services.count > 0 && (
            <section className="section">
              <div className="section-head">
                <h2>
                  Услуги <span className="muted">{data.services.count}</span>
                </h2>
                {data.services.count > 4 && <Link to={link('/services')}>Все услуги</Link>}
              </div>
              <div className="grid-services">
                {data.services.results.map((service) => (
                  <ServiceCard key={service.id} service={service} />
                ))}
              </div>
            </section>
          )}

          {data.posts.count > 0 && (
            <section className="section">
              <div className="section-head">
                <h2>
                  Публикации <span className="muted">{data.posts.count}</span>
                </h2>
                {data.posts.count > 3 && <Link to={link('/posts')}>Все публикации</Link>}
              </div>
              <div className="grid-posts">
                {data.posts.results.map((post) => (
                  <PostCard key={post.id} post={post} />
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  )
}

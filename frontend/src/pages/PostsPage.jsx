import { Newspaper, PenLine } from 'lucide-react'
import PostCard, { PostCardSkeleton } from '../components/cards/PostCard'
import Button from '../components/ui/Button'
import Pagination from '../components/ui/Pagination'
import { EmptyState, ErrorState } from '../components/ui/Feedback'
import { postsApi } from '../api'
import { useListing } from '../hooks/useListing'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function PostsPage() {
  useDocumentTitle('Лента')
  const { items, count, loading, error, reload, params, setParams, page } = useListing(postsApi)

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>Лента</h1>
          <p>Новости магазинов, работы мастеров и советы соседей</p>
        </div>
        <Button to="/posts/new" variant="primary" icon={<PenLine size={18} />}>
          Написать
        </Button>
      </div>

      {params.search && (
        <p className="muted" style={{ marginBottom: 'var(--space-5)' }}>
          По запросу «{params.search}»
        </p>
      )}

      {error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : loading ? (
        <div className="grid-posts">
          {Array.from({ length: 6 }).map((_, index) => (
            <PostCardSkeleton key={index} />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Newspaper}
          title="Публикаций пока нет"
          text="Покажите свою работу или расскажите о новинках магазина."
          action="Написать публикацию"
          actionTo="/posts/new"
        />
      ) : (
        <div className="grid-posts">
          {items.map((post) => (
            <PostCard key={post.id} post={post} />
          ))}
        </div>
      )}

      <Pagination page={page} count={count} onChange={(next) => setParams({ page: next })} />
    </div>
  )
}

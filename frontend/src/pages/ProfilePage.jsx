import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Ban, MapPin, MessageCircle, Pencil, Plus, Star, UserCheck, UserPlus } from 'lucide-react'
import Avatar from '../components/ui/Avatar'
import VerifiedBadge from '../components/ui/VerifiedBadge'
import Button from '../components/ui/Button'
import ProductCard, { ProductCardSkeleton } from '../components/cards/ProductCard'
import ServiceCard from '../components/cards/ServiceCard'
import PostCard from '../components/cards/PostCard'
import Reviews from '../components/Reviews'
import StatsPanel from '../components/StatsPanel'
import BookingWidget from '../components/BookingWidget'
import ReportButton from '../components/ReportButton'
import ConfirmButton from '../components/ui/ConfirmButton'
import { EmptyState, ErrorState, PageLoader } from '../components/ui/Feedback'
import { OrnamentField } from '../components/ui/Ornament'
import { followsApi, postsApi, productsApi, profilesApi, servicesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useStartChat } from '../hooks/useStartChat'
import { useBlock } from '../hooks/useBlock'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { ACCOUNT_TYPES } from '../config'
import { errorMessage } from '../utils/errors'
import { formatDate, plural } from '../utils/format'

function useFollow(profile, me) {
  const toast = useToast()
  const [follow, setFollow] = useState(null)
  const [busy, setBusy] = useState(false)
  const [followers, setFollowers] = useState(0)

  useEffect(() => {
    if (!profile) return
    setFollowers(profile.followers_count)
    if (!me || me.id === profile.user) return
    followsApi
      .list({ follower: me.id, following: profile.user })
      .then((page) => setFollow(page.results[0] || null))
      .catch(() => {})
  }, [profile, me])

  async function toggle() {
    setBusy(true)
    try {
      if (follow) {
        await followsApi.unfollow(follow.id)
        setFollow(null)
        setFollowers((count) => count - 1)
      } else {
        setFollow(await followsApi.follow(profile.user))
        setFollowers((count) => count + 1)
      }
    } catch (error) {
      toast.error(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return { isFollowing: Boolean(follow), toggle, busy, followers }
}

function ListingsTab({ load, deps, render, gridClass, empty }) {
  const { data, loading, error, reload } = useAsync(load, deps)
  if (loading) {
    return (
      <div className="grid-products">
        {Array.from({ length: 4 }).map((_, index) => (
          <ProductCardSkeleton key={index} />
        ))}
      </div>
    )
  }
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.results.length) return <EmptyState title={empty} />
  return <div className={gridClass}>{data.results.map(render)}</div>
}

export default function ProfilePage() {
  const { profileId } = useParams()
  const { user } = useAuth()
  const { startChat, starting } = useStartChat()

  const { data: profile, loading, error, reload } = useAsync(
    () => (profileId ? profilesApi.get(profileId) : profilesApi.me()),
    [profileId]
  )
  const isMe = Boolean(user && profile && user.id === profile.user)
  const follow = useFollow(profile, user)
  const block = useBlock(profile && !isMe ? profile.user : null)
  useDocumentTitle(profile?.full_name)

  const defaultTab = profile?.account_type === 'master' ? 'services' : profile?.account_type === 'shop' ? 'products' : 'posts'
  const [tab, setTab] = useState(null)
  const activeTab = tab || defaultTab

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  // Товары и услуги — у магазинов и мастеров (у покупателя их нет)
  const isSeller = profile.account_type !== 'customer'
  const tabs = [
    isSeller && { id: 'products', label: 'Товары' },
    isSeller && { id: 'services', label: 'Услуги' },
    { id: 'posts', label: 'Публикации' },
    profile.account_type !== 'customer' && { id: 'reviews', label: 'Отзывы', count: profile.reviews_count },
    // Статистику видит только сам продавец
    isMe && isSeller && { id: 'stats', label: 'Статистика' },
  ].filter(Boolean)

  return (
    <div className="page container">
      <div className={`profile-cover ${profile.banner ? 'has-banner' : ''}`} aria-hidden="true">
        {profile.banner ? <img src={profile.banner} alt="" /> : <OrnamentField />}
      </div>

      <div className="profile-head">
        <Avatar src={profile.avatar} name={profile.full_name} size={112} />

        <div className="profile-info">
          <h1>
            {profile.full_name} {profile.is_verified && <VerifiedBadge size={22} />}
          </h1>
          <div className="meta-row">
            <span className="badge">{ACCOUNT_TYPES[profile.account_type]?.label}</span>
            {profile.city && (
              <span>
                <MapPin size={15} /> {profile.city}
              </span>
            )}
            <span>На площадке с {formatDate(profile.created_at)}</span>
          </div>
          {profile.bio && <p className="profile-bio">{profile.bio}</p>}
        </div>

        <div className="profile-actions">
          {isMe ? (
            <>
              <Button to="/profile/edit" icon={<Pencil size={18} />}>
                Редактировать
              </Button>
              <Button to="/new" variant="primary" icon={<Plus size={18} />}>
                Разместить
              </Button>
            </>
          ) : (
            <>
              <Button variant="primary" icon={<MessageCircle size={18} />} loading={starting} onClick={() => startChat(profile.user)}>
                Написать
              </Button>
              {user && !block.blocked_by_me && !block.blocked_me && (
                <Button
                  icon={follow.isFollowing ? <UserCheck size={18} /> : <UserPlus size={18} />}
                  loading={follow.busy}
                  onClick={follow.toggle}
                  aria-pressed={follow.isFollowing}
                >
                  {follow.isFollowing ? 'Вы подписаны' : 'Подписаться'}
                </Button>
              )}
              {user &&
                (block.blocked_by_me ? (
                  <Button icon={<Ban size={18} />} loading={block.busy} onClick={block.toggle}>
                    Разблокировать
                  </Button>
                ) : (
                  <ConfirmButton
                    variant="ghost"
                    onConfirm={async () => (await block.toggle()) && reload()}
                    confirmText="Заблокировать? Он не сможет писать вам"
                  >
                    <Ban size={18} /> Заблокировать
                  </ConfirmButton>
                ))}
              <ReportButton type="user" id={profile.user} size={null} />
              {profile.account_type === 'master' && <BookingWidget masterId={profile.user} />}
            </>
          )}
        </div>
      </div>

      <div className="profile-stats">
        {profile.account_type !== 'customer' && (
          <div>
            <strong>
              {profile.rating ? (
                <span className="rating">
                  <Star size={18} fill="currentColor" /> {profile.rating}
                </span>
              ) : (
                '—'
              )}
            </strong>
            <span>
              {profile.reviews_count} {plural(profile.reviews_count, 'отзыв', 'отзыва', 'отзывов')}
            </span>
          </div>
        )}
        <div>
          <strong>{follow.followers}</strong>
          <span>{plural(follow.followers, 'подписчик', 'подписчика', 'подписчиков')}</span>
        </div>
      </div>

      <div className="section">
        <div className="tabs" role="tablist">
          {tabs.map((item) => (
            <button
              key={item.id}
              role="tab"
              aria-selected={activeTab === item.id}
              className={`tab ${activeTab === item.id ? 'is-active' : ''}`}
              onClick={() => setTab(item.id)}
            >
              {item.label}
              {item.count > 0 && <span className="tab-count">{item.count}</span>}
            </button>
          ))}
        </div>

        {activeTab === 'products' && (
          <ListingsTab
            load={() => productsApi.list({ owner: profile.user, page_size: 40 })}
            deps={[profile.user]}
            gridClass="grid-products"
            render={(item) => <ProductCard key={item.id} product={item} />}
            empty={
              !isMe
                ? 'Товаров пока нет'
                : profile.account_type === 'shop'
                  ? 'Вы ещё не разместили товары'
                  : 'Товары размещают магазины — тип аккаунта можно сменить в «Редактировать»'
            }
          />
        )}
        {activeTab === 'services' && (
          <ListingsTab
            load={() => servicesApi.list({ owner: profile.user, page_size: 40 })}
            deps={[profile.user]}
            gridClass="grid-services"
            render={(item) => <ServiceCard key={item.id} service={item} />}
            empty={
              !isMe
                ? 'Услуг пока нет'
                : profile.account_type === 'master'
                  ? 'Вы ещё не добавили услуги'
                  : 'Услуги добавляют мастера — тип аккаунта можно сменить в «Редактировать»'
            }
          />
        )}
        {activeTab === 'posts' && (
          <ListingsTab
            load={() => postsApi.list({ author: profile.user, page_size: 40 })}
            deps={[profile.user]}
            gridClass="grid-posts"
            render={(item) => <PostCard key={item.id} post={item} />}
            empty="Публикаций пока нет"
          />
        )}
        {activeTab === 'reviews' && <Reviews profileId={profile.id} ownerUserId={profile.user} />}
        {activeTab === 'stats' && <StatsPanel />}
      </div>
    </div>
  )
}

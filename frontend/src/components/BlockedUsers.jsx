import { Link } from 'react-router-dom'
import Avatar from './ui/Avatar'
import Button from './ui/Button'
import { moderationApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'

// Настройки профиля: кого я заблокировал, с кнопкой «Разблокировать»
export default function BlockedUsers() {
  const toast = useToast()
  const { data, loading, setData } = useAsync(() => moderationApi.blocks(), [])
  const list = data?.results || []

  async function unblock(item) {
    try {
      await moderationApi.unblock(item.blocked.id)
      setData((page) => ({ ...page, results: page.results.filter((x) => x.id !== item.id) }))
      toast.success(`@${item.blocked.username} разблокирован`)
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <section className="panel form">
      <h2 className="detail-section-title">Заблокированные пользователи</h2>
      {loading ? null : list.length === 0 ? (
        <p className="muted text-sm">Вы никого не блокировали.</p>
      ) : (
        <div className="stack">
          {list.map((item) => (
            <div key={item.id} className="blocked-row">
              <Link to={item.blocked.profile_id ? `/users/${item.blocked.profile_id}` : '#'} className="seller-head">
                <Avatar src={item.blocked.avatar} name={item.blocked.full_name || item.blocked.username} size={40} />
                <span>
                  <strong>@{item.blocked.username}</strong>
                  <small>{item.blocked.full_name}</small>
                </span>
              </Link>
              <Button size="sm" onClick={() => unblock(item)}>
                Разблокировать
              </Button>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}

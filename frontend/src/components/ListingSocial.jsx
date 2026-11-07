import { useMemo, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Heart, MessageSquare } from 'lucide-react'
import Avatar from './ui/Avatar'
import Button from './ui/Button'
import { Alert } from './ui/Feedback'
import { listingSocialApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage, fieldErrors } from '../utils/errors'
import { plural, timeAgo } from '../utils/format'

/*
  Лайки и комментарии под товаром или услугой.
  <ListingSocial kind="products" id={product.id} ownerId={product.owner_id} />
*/
export default function ListingSocial({ kind, id, ownerId }) {
  const api = useMemo(() => listingSocialApi(kind), [kind])
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const location = useLocation()

  const likes = useAsync(() => api.likes(id), [kind, id])
  const comments = useAsync(() => api.comments(id, { page_size: 100 }), [kind, id])
  const [liking, setLiking] = useState(false)
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  const state = likes.data || { likes_count: 0, is_liked: false }
  const list = comments.data?.results || []

  async function toggleLike() {
    if (!user) {
      navigate('/login', { state: { from: location.pathname } })
      return
    }
    setLiking(true)
    const liked = state.is_liked
    // Сразу показываем результат, потом подтверждаем у сервера
    likes.setData({ ...state, is_liked: !liked, likes_count: state.likes_count + (liked ? -1 : 1) })
    try {
      likes.setData(await (liked ? api.unlike(id) : api.like(id)))
    } catch (err) {
      likes.setData(state)
      toast.error(errorMessage(err))
    } finally {
      setLiking(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    if (!text.trim()) {
      setError('Напишите комментарий')
      return
    }
    setSending(true)
    setError('')
    try {
      const comment = await api.comment(id, text.trim())
      comments.setData((page) => ({ ...page, results: [...(page?.results || []), comment] }))
      setText('')
    } catch (err) {
      setError(fieldErrors(err).text || errorMessage(err))
    } finally {
      setSending(false)
    }
  }

  async function remove(comment) {
    try {
      await api.removeComment(comment.id)
      comments.setData((page) => ({ ...page, results: page.results.filter((item) => item.id !== comment.id) }))
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  const canDelete = (comment) => user && (user.id === comment.user_id || user.id === ownerId || user.is_staff)

  return (
    <section className="section listing-social">
      <div className="post-bar">
        <div className="detail-owner-actions">
          <Button
            className={`like-button ${state.is_liked ? 'is-liked' : ''}`}
            icon={<Heart size={18} fill={state.is_liked ? 'currentColor' : 'none'} />}
            onClick={toggleLike}
            disabled={liking}
            aria-pressed={state.is_liked}
            aria-label={state.is_liked ? 'Убрать лайк' : 'Нравится'}
          >
            {state.likes_count}
          </Button>
          <span className="meta-row">
            <span>
              <MessageSquare size={16} /> {list.length}
            </span>
          </span>
        </div>
      </div>

      <div className="comments" aria-label="Комментарии">
        <h2 className="detail-section-title">
          {list.length} {plural(list.length, 'комментарий', 'комментария', 'комментариев')}
        </h2>

        {list.map((comment) => (
          <article key={comment.id} className="comment">
            <Avatar name={comment.user} size={36} />
            <div className="comment-body">
              <div className="comment-head">
                <strong>@{comment.user}</strong>
                {comment.user_id === ownerId && <span className="badge badge-neutral">автор</span>}
                <span>{timeAgo(comment.created_at)}</span>
              </div>
              <p className="comment-text">{comment.text}</p>
              {canDelete(comment) && (
                <button className="comment-delete" onClick={() => remove(comment)}>
                  Удалить
                </button>
              )}
            </div>
          </article>
        ))}

        {user ? (
          <form className="comment-form" onSubmit={submit}>
            <div className={`field ${error ? 'has-error' : ''}`}>
              <label className="visually-hidden" htmlFor={`comment-${kind}-${id}`}>
                Комментарий
              </label>
              <textarea
                id={`comment-${kind}-${id}`}
                className="textarea"
                value={text}
                maxLength={1000}
                onChange={(event) => setText(event.target.value)}
                placeholder="Задайте вопрос или оставьте комментарий"
              />
              {error && <span className="field-error">{error}</span>}
            </div>
            <div>
              <Button type="submit" variant="primary" loading={sending}>
                Отправить
              </Button>
            </div>
          </form>
        ) : (
          <Alert>
            <Link to="/login" state={{ from: location.pathname }}>Войдите</Link>, чтобы поставить лайк или оставить комментарий.
          </Alert>
        )}
      </div>
    </section>
  )
}

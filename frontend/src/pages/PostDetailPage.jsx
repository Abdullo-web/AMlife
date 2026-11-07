import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Heart, MessageCircle, MessageSquare, Pencil, Trash2 } from 'lucide-react'
import Avatar from '../components/ui/Avatar'
import Button from '../components/ui/Button'
import ConfirmButton from '../components/ui/ConfirmButton'
import Photo from '../components/ui/Photo'
import { Alert, ErrorState, PageLoader } from '../components/ui/Feedback'
import { commentsApi, postsApi, profilesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useStartChat } from '../hooks/useStartChat'
import ReportButton from '../components/ReportButton'
import { errorMessage, fieldErrors } from '../utils/errors'
import { formatDate, plural, timeAgo } from '../utils/format'

function Comments({ postId, onCountChange }) {
  const { user } = useAuth()
  const toast = useToast()
  const { data, loading, setData } = useAsync(() => commentsApi.list(postId, { page_size: 100 }), [postId])
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const comments = data?.results || []

  async function submit(event) {
    event.preventDefault()
    if (!text.trim()) {
      setError('Напишите комментарий')
      return
    }
    setSending(true)
    setError('')
    try {
      const comment = await commentsApi.create(postId, text.trim())
      setData((page) => ({ ...page, results: [...(page?.results || []), comment] }))
      onCountChange(1)
      setText('')
    } catch (err) {
      setError(fieldErrors(err).text || errorMessage(err))
    } finally {
      setSending(false)
    }
  }

  async function remove(comment) {
    try {
      await commentsApi.remove(comment.id)
      setData((page) => ({ ...page, results: page.results.filter((item) => item.id !== comment.id) }))
      onCountChange(-1)
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <section className="comments" aria-label="Комментарии">
      <h2 className="detail-section-title">
        {comments.length} {plural(comments.length, 'комментарий', 'комментария', 'комментариев')}
      </h2>

      {!loading &&
        comments.map((comment) => (
          <article key={comment.id} className="comment">
            <Avatar name={comment.user} size={36} />
            <div className="comment-body">
              <div className="comment-head">
                <strong>{comment.user}</strong>
                <span>{timeAgo(comment.created_at)}</span>
              </div>
              <p className="comment-text">{comment.text}</p>
              {(user?.id === comment.user_id || user?.is_staff) && (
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
            <label className="visually-hidden" htmlFor="comment-text">
              Комментарий
            </label>
            <textarea
              id="comment-text"
              className="textarea"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Ваш комментарий"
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
          <Link to="/login">Войдите</Link>, чтобы оставить комментарий.
        </Alert>
      )}
    </section>
  )
}

export default function PostDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { data: post, loading, error, reload, setData } = useAsync(() => postsApi.get(id), [id])
  const [liking, setLiking] = useState(false)
  const { startChat, starting } = useStartChat()
  // Профиль автора: аватар и ссылка на страницу
  const { data: authorProfile } = useAsync(
    () => (post ? profilesApi.byUser(post.author_id) : null),
    [post?.author_id]
  )
  useDocumentTitle(post?.title)

  if (loading) return <PageLoader />
  if (error) return <div className="page container"><ErrorState error={error} onRetry={reload} /></div>

  const isAuthor = user?.id === post.author_id

  async function toggleLike() {
    if (!user) {
      navigate('/login', { state: { from: `/posts/${post.id}` } })
      return
    }
    setLiking(true)
    const liked = post.is_liked
    // Сразу показываем результат, потом подтверждаем у сервера
    setData((current) => ({
      ...current,
      is_liked: !liked,
      likes_count: current.likes_count + (liked ? -1 : 1),
    }))
    try {
      if (liked) await postsApi.unlike(post.id)
      else await postsApi.like(post.id)
    } catch (err) {
      setData((current) => ({ ...current, is_liked: liked, likes_count: current.likes_count + (liked ? 1 : -1) }))
      toast.error(errorMessage(err))
    } finally {
      setLiking(false)
    }
  }

  async function remove() {
    try {
      await postsApi.remove(post.id)
      toast.success('Публикация удалена')
      navigate('/posts')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <div className="page container">
      <article className="post-detail">
        <Link to="/posts" className="btn btn-ghost btn-sm">
          <ArrowLeft size={16} /> Лента
        </Link>

        <h1>{post.title}</h1>

        <div className="post-author-row">
          <Link to={authorProfile ? `/users/${authorProfile.id}` : '#'} className="seller-head">
            <Avatar src={authorProfile?.avatar} name={authorProfile?.full_name || post.author} size={40} />
            <span>
              <strong>{authorProfile?.full_name || post.author}</strong>
              <small>
                @{post.author} · {formatDate(post.created_at)}
              </small>
            </span>
          </Link>
          {!isAuthor && (
            <Button
              variant="primary"
              size="sm"
              icon={<MessageCircle size={16} />}
              loading={starting}
              onClick={() => (user ? startChat(post.author_id) : navigate('/login', { state: { from: `/posts/${post.id}` } }))}
            >
              Написать
            </Button>
          )}
          {!isAuthor && <ReportButton type="post" id={post.id} />}
        </div>

        {post.image && <Photo src={post.image} alt={post.title} ratio="16 / 10" className="detail-photo" eager />}

        <p className="detail-description" style={{ marginTop: post.image ? 0 : 'var(--space-6)' }}>
          {post.description}
        </p>

        <div className="post-bar">
          <div className="detail-owner-actions">
            <Button
              className={`like-button ${post.is_liked ? 'is-liked' : ''}`}
              icon={<Heart size={18} fill={post.is_liked ? 'currentColor' : 'none'} />}
              onClick={toggleLike}
              disabled={liking}
              aria-pressed={post.is_liked}
            >
              {post.likes_count}
            </Button>
            <span className="meta-row">
              <span>
                <MessageSquare size={16} /> {post.comments_count}
              </span>
            </span>
          </div>

          {(isAuthor || user?.is_staff) && (
            <div className="detail-owner-actions">
              {isAuthor && (
                <Button to={`/posts/${post.id}/edit`} size="sm" icon={<Pencil size={16} />}>
                  Изменить
                </Button>
              )}
              <ConfirmButton onConfirm={remove} size="sm">
                <Trash2 size={16} /> Удалить
              </ConfirmButton>
            </div>
          )}
        </div>

        <Comments
          postId={post.id}
          onCountChange={(delta) => setData((current) => ({ ...current, comments_count: current.comments_count + delta }))}
        />
      </article>
    </div>
  )
}

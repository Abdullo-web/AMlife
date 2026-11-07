import { useState } from 'react'
import { Link } from 'react-router-dom'
import { MessageSquareQuote, Star } from 'lucide-react'
import Avatar from './ui/Avatar'
import Button from './ui/Button'
import Field from './ui/Field'
import { Alert, EmptyState } from './ui/Feedback'
import { reviewsApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage, fieldErrors } from '../utils/errors'
import { formatDate } from '../utils/format'

export function Stars({ value, size = 15 }) {
  return (
    <span className="stars" aria-label={`Оценка ${value} из 5`}>
      {[1, 2, 3, 4, 5].map((number) => (
        <Star key={number} size={size} fill={number <= value ? 'currentColor' : 'none'} />
      ))}
    </span>
  )
}

function ReviewForm({ profileId, onCreated }) {
  const toast = useToast()
  const [rating, setRating] = useState(0)
  const [text, setText] = useState('')
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!rating) {
      setErrors({ rating: 'Поставьте оценку от 1 до 5' })
      return
    }
    setSaving(true)
    setErrors({})
    try {
      const review = await reviewsApi.create({ profile: profileId, rating, text })
      toast.success('Отзыв опубликован')
      setRating(0)
      setText('')
      onCreated(review)
    } catch (error) {
      setErrors({ ...fieldErrors(error), common: errorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="panel form" onSubmit={submit} style={{ marginBottom: 'var(--space-6)' }}>
      <h3>Оставить отзыв</h3>
      {errors.common && !errors.rating && !errors.profile && <Alert type="error">{errors.common}</Alert>}
      {errors.profile && <Alert type="error">{errors.profile}</Alert>}

      <div className="field">
        <span className="field-label">Оценка</span>
        <div className="stars stars-input" role="radiogroup" aria-label="Оценка">
          {[1, 2, 3, 4, 5].map((number) => (
            <button
              type="button"
              key={number}
              role="radio"
              aria-checked={rating === number}
              aria-label={`${number} из 5`}
              className={number <= rating ? 'is-on' : ''}
              onClick={() => setRating(number)}
            >
              <Star size={26} fill={number <= rating ? 'currentColor' : 'none'} />
            </button>
          ))}
        </div>
        {errors.rating && <span className="field-error">{errors.rating}</span>}
      </div>

      <Field label="Комментарий" error={errors.text}>
        <textarea className="textarea" value={text} onChange={(event) => setText(event.target.value)} placeholder="Что понравилось, что нет" />
      </Field>

      <div>
        <Button type="submit" variant="primary" loading={saving}>
          Опубликовать отзыв
        </Button>
      </div>
    </form>
  )
}

/*
  Отзывы о профиле (продавце или мастере).
  ownerUserId — чтобы не предлагать оставить отзыв самому себе.
*/
export default function Reviews({ profileId, ownerUserId }) {
  const { user } = useAuth()
  const { data, loading, setData } = useAsync(() => reviewsApi.list(profileId, { page_size: 50 }), [profileId])
  const reviews = data?.results || []
  const alreadyReviewed = reviews.some((review) => review.author_id === user?.id)
  const canReview = user && user.id !== ownerUserId && !alreadyReviewed

  return (
    <div>
      {canReview && (
        <ReviewForm
          profileId={profileId}
          onCreated={(review) => setData((page) => ({ ...page, results: [review, ...(page?.results || [])] }))}
        />
      )}
      {!user && (
        <p className="muted text-sm" style={{ marginBottom: 'var(--space-4)' }}>
          <Link to="/login" className="text-link">Войдите</Link>, чтобы оставить отзыв.
        </p>
      )}

      {loading ? null : reviews.length === 0 ? (
        <EmptyState icon={MessageSquareQuote} title="Отзывов пока нет" text="Здесь появятся отзывы покупателей." />
      ) : (
        <div>
          {reviews.map((review) => (
            <article key={review.id} className="review">
              <div className="review-head">
                <span className="seller-head">
                  <Avatar name={review.author} size={32} />
                  <strong className="text-sm">{review.author}</strong>
                </span>
                <span className="muted text-sm">{formatDate(review.created_at)}</span>
              </div>
              <Stars value={review.rating} />
              {review.text && <p className="comment-text">{review.text}</p>}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

import { useRef, useState } from 'react'
import { Plus } from 'lucide-react'
import Avatar from './ui/Avatar'
import Button from './ui/Button'
import StoryViewer from './StoryViewer'
import { storiesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { ALLOWED_IMAGE_TYPES, MAX_IMAGE_MB } from '../config'
import { errorMessage } from '../utils/errors'

// Публикация: фото + подпись
function StoryComposer({ file, onClose, onPublished }) {
  const toast = useToast()
  const [caption, setCaption] = useState('')
  const [sending, setSending] = useState(false)
  const [preview] = useState(() => URL.createObjectURL(file))

  async function publish() {
    setSending(true)
    try {
      await storiesApi.create(file, caption.trim())
      toast.success('Сторис опубликована — её увидят 24 часа')
      onPublished()
    } catch (error) {
      toast.error(errorMessage(error))
      setSending(false)
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal panel form" role="dialog" aria-modal="true" aria-label="Новая сторис">
        <img src={preview} alt="" className="story-composer-preview" />
        <input
          className="input"
          maxLength={200}
          value={caption}
          onChange={(event) => setCaption(event.target.value)}
          placeholder="Подпись (необязательно)"
          aria-label="Подпись"
        />
        <div className="form-actions">
          <Button variant="primary" loading={sending} onClick={publish}>
            Опубликовать на 24 часа
          </Button>
          <Button variant="ghost" onClick={onClose}>
            Отмена
          </Button>
        </div>
      </div>
    </div>
  )
}

/* Кружки сторис вверху главной. Цветная рамка — есть непросмотренные. */
export default function StoriesBar() {
  const { user } = useAuth()
  const toast = useToast()
  const { data, setData, reload } = useAsync(() => storiesApi.list(), [user?.id])
  const [open, setOpen] = useState(null)
  const [file, setFile] = useState(null)
  const input = useRef(null)

  const groups = data || []
  const canPublish = user && user.profile.account_type !== 'customer'
  const hasMine = groups.some((g) => g.is_mine)
  if (!groups.length && !canPublish) return null

  function pick(event) {
    const chosen = event.target.files[0]
    event.target.value = ''
    if (!chosen) return
    if (!ALLOWED_IMAGE_TYPES.includes(chosen.type)) return toast.error('Подойдут только JPEG, PNG или WEBP.')
    if (chosen.size > MAX_IMAGE_MB * 1024 * 1024) return toast.error(`Фото больше ${MAX_IMAGE_MB} МБ.`)
    setFile(chosen)
  }

  function markSeen(authorId, storyId) {
    setData((list) =>
      list.map((g) =>
        g.author.id !== authorId
          ? g
          : (() => {
              const stories = g.stories.map((s) => (s.id === storyId ? { ...s, seen: true } : s))
              return { ...g, stories, has_unseen: stories.some((s) => !s.seen) }
            })()
      )
    )
  }

  return (
    <section className="stories-bar container" aria-label="Сторис">
      {canPublish && !hasMine && (
        <button type="button" className="story-circle is-add" onClick={() => input.current?.click()}>
          <span className="story-ring">
            <Avatar src={user.profile.avatar} name={user.profile.full_name || user.username} size={60} />
            <span className="story-add-icon"><Plus size={14} /></span>
          </span>
          <small>Ваша сторис</small>
        </button>
      )}
      {groups.map((group, index) => (
        <button
          type="button"
          key={group.author.id}
          className={`story-circle ${group.has_unseen ? 'is-unseen' : ''}`}
          onClick={() => setOpen(index)}
        >
          <span className="story-ring">
            <Avatar src={group.author.avatar} name={group.author.full_name || group.author.username} size={60} />
            {group.is_mine && canPublish && (
              <span
                className="story-add-icon"
                role="button"
                tabIndex={0}
                aria-label="Добавить ещё сторис"
                onClick={(event) => {
                  event.stopPropagation()
                  input.current?.click()
                }}
              >
                <Plus size={14} />
              </span>
            )}
          </span>
          <small>{group.is_mine ? 'Вы' : group.author.full_name || group.author.username}</small>
        </button>
      ))}
      <input ref={input} type="file" accept={ALLOWED_IMAGE_TYPES.join(',')} hidden onChange={pick} />

      {open !== null && groups[open] && (
        <StoryViewer
          groups={groups}
          startGroup={open}
          onClose={() => setOpen(null)}
          onSeen={markSeen}
          onDeleted={() => reload()}
        />
      )}
      {file && (
        <StoryComposer
          file={file}
          onClose={() => setFile(null)}
          onPublished={() => {
            setFile(null)
            reload()
          }}
        />
      )}
    </section>
  )
}

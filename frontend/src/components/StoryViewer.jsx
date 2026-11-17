import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Eye, Trash2, X } from 'lucide-react'
import Avatar from './ui/Avatar'
import VerifiedBadge from './ui/VerifiedBadge'
import { storiesApi } from '../api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { errorMessage } from '../utils/errors'
import { timeAgo } from '../utils/format'

const DURATION = 5000 // мс на один кадр

/*
  Просмотр сторис на весь экран: полоски прогресса, касание слева/справа,
  стрелки на клавиатуре, Esc — закрыть. Свои: число просмотров и «Удалить».
*/
export default function StoryViewer({ groups, startGroup, onClose, onSeen, onDeleted }) {
  const { user } = useAuth()
  const toast = useToast()
  const [groupIndex, setGroupIndex] = useState(startGroup)
  const [storyIndex, setStoryIndex] = useState(() => {
    const first = groups[startGroup].stories.findIndex((s) => !s.seen)
    return first === -1 ? 0 : first
  })
  const [progress, setProgress] = useState(0)
  const [paused, setPaused] = useState(false)
  const [viewers, setViewers] = useState(null)
  const started = useRef(Date.now())
  const elapsedBefore = useRef(0)

  const group = groups[groupIndex]
  const story = group?.stories[storyIndex]

  const next = useCallback(() => {
    setViewers(null)
    if (storyIndex < group.stories.length - 1) setStoryIndex(storyIndex + 1)
    else if (groupIndex < groups.length - 1) {
      setGroupIndex(groupIndex + 1)
      setStoryIndex(0)
    } else onClose()
  }, [storyIndex, groupIndex, group, groups.length, onClose])

  const prev = useCallback(() => {
    setViewers(null)
    if (storyIndex > 0) setStoryIndex(storyIndex - 1)
    else if (groupIndex > 0) {
      setGroupIndex(groupIndex - 1)
      setStoryIndex(groups[groupIndex - 1].stories.length - 1)
    }
  }, [storyIndex, groupIndex, groups])

  // Новый кадр: сбрасываем таймер и отмечаем просмотр
  useEffect(() => {
    if (!story) return
    started.current = Date.now()
    elapsedBefore.current = 0
    setProgress(0)
    if (user && !group.is_mine && !story.seen) {
      storiesApi.view(story.id).catch(() => {})
      onSeen(group.author.id, story.id)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupIndex, storyIndex])

  // Таймер кадра (пауза — пока держат палец или открыт список зрителей)
  useEffect(() => {
    if (paused || viewers) {
      elapsedBefore.current += Date.now() - started.current
      return undefined
    }
    started.current = Date.now()
    const timer = setInterval(() => {
      const value = (elapsedBefore.current + Date.now() - started.current) / DURATION
      if (value >= 1) next()
      else setProgress(value)
    }, 50)
    return () => clearInterval(timer)
  }, [paused, viewers, next])

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'ArrowRight') next()
      if (event.key === 'ArrowLeft') prev()
    }
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [next, prev, onClose])

  if (!story) return null

  async function remove() {
    try {
      await storiesApi.remove(story.id)
      toast.success('Сторис удалена')
      onDeleted(story.id)
      onClose()
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  async function showViewers() {
    try {
      setViewers(await storiesApi.viewers(story.id))
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <div className="story-viewer" role="dialog" aria-modal="true" aria-label={`Сторис ${group.author.username}`}>
      <div className="story-frame">
        <div className="story-progress">
          {group.stories.map((item, i) => (
            <span key={item.id}>
              <span style={{ width: `${i < storyIndex ? 100 : i === storyIndex ? progress * 100 : 0}%` }} />
            </span>
          ))}
        </div>

        <div className="story-head">
          <Link to={group.author.profile_id ? `/users/${group.author.profile_id}` : '#'} className="story-author" onClick={onClose}>
            <Avatar src={group.author.avatar} name={group.author.full_name || group.author.username} size={34} />
            <strong>{group.author.full_name || group.author.username}</strong>
            {group.author.is_verified && <VerifiedBadge size={14} />}
            <small>{timeAgo(story.created_at)}</small>
          </Link>
          <button type="button" className="story-close" aria-label="Закрыть" onClick={onClose}>
            <X size={24} />
          </button>
        </div>

        <img src={story.image} alt={story.caption || 'Сторис'} className="story-image" />
        {story.caption && <p className="story-caption">{story.caption}</p>}

        {/* Касание: левая треть — назад, остальное — вперёд; удержание — пауза */}
        <button
          type="button"
          className="story-tap is-prev"
          aria-label="Предыдущая"
          onClick={prev}
          onPointerDown={() => setPaused(true)}
          onPointerUp={() => setPaused(false)}
          onPointerLeave={() => setPaused(false)}
        >
          <ChevronLeft size={28} />
        </button>
        <button
          type="button"
          className="story-tap is-next"
          aria-label="Следующая"
          onClick={next}
          onPointerDown={() => setPaused(true)}
          onPointerUp={() => setPaused(false)}
          onPointerLeave={() => setPaused(false)}
        >
          <ChevronRight size={28} />
        </button>

        {group.is_mine && (
          <div className="story-owner">
            <button type="button" onClick={showViewers}>
              <Eye size={18} /> Кто смотрел
            </button>
            <button type="button" onClick={remove}>
              <Trash2 size={18} /> Удалить
            </button>
          </div>
        )}

        {viewers && (
          <div className="story-viewers">
            <div className="story-viewers-head">
              <strong>Просмотры: {viewers.count}</strong>
              <button type="button" aria-label="Закрыть список" onClick={() => setViewers(null)}>
                <X size={20} />
              </button>
            </div>
            {viewers.results.length === 0 ? (
              <p className="muted">Пока никто не смотрел</p>
            ) : (
              viewers.results.map((person) => (
                <div key={person.id} className="seller-head">
                  <Avatar src={person.avatar} name={person.full_name || person.username} size={32} />
                  <span>
                    <strong>@{person.username}</strong>
                    <small>{person.full_name}</small>
                  </span>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  )
}

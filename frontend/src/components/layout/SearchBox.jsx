import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Camera, Search } from 'lucide-react'
import Avatar from '../ui/Avatar'
import VerifiedBadge from '../ui/VerifiedBadge'
import { profilesApi } from '../../api'
import { ACCOUNT_TYPES } from '../../config'

/*
  Поиск по словам + кнопка поиска по фото.
  Пока печатаете — под полем появляются люди (как в Instagram):
  по имени пользователя (@user1) и по имени профиля. Enter — все результаты.
  size="lg" — большой вариант для главной страницы.
*/

// Люди по запросу: «@user» и «user» ищутся одинаково
function usePeople(query) {
  const [people, setPeople] = useState([])
  useEffect(() => {
    const text = query.trim().replace(/^@/, '')
    if (!text) {
      setPeople([])
      return undefined
    }
    let cancelled = false
    // Ждём, пока человек допечатает, чтобы не слать запрос на каждую букву
    const timer = setTimeout(() => {
      profilesApi
        .list({ search: text, page_size: 6 })
        .then((page) => !cancelled && setPeople(page.results))
        .catch(() => !cancelled && setPeople([]))
    }, 250)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [query])
  return people
}

export default function SearchBox({ size, autoFocus = false, onSubmitted }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const people = usePeople(open ? query : '')
  const boxRef = useRef(null)

  // На странице поиска поле показывает текущий запрос
  useEffect(() => {
    if (location.pathname === '/search') {
      setQuery(new URLSearchParams(location.search).get('q') || '')
    }
    setOpen(false)
  }, [location])

  // Клик мимо — список закрывается
  useEffect(() => {
    function close(event) {
      if (boxRef.current && !boxRef.current.contains(event.target)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  function goToProfile(profile) {
    setOpen(false)
    navigate(`/users/${profile.id}`)
    onSubmitted?.()
  }

  function goToResults() {
    const text = query.trim()
    if (!text) return
    setOpen(false)
    navigate(`/search?q=${encodeURIComponent(text)}`)
    onSubmitted?.()
  }

  function submit(event) {
    event.preventDefault()
    // Стрелками выбрали человека — Enter открывает его профиль
    if (open && active >= 0 && people[active]) goToProfile(people[active])
    else goToResults()
  }

  function onKeyDown(event) {
    if (!open || !people.length) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((index) => (index + 1) % people.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((index) => (index <= 0 ? people.length - 1 : index - 1))
    } else if (event.key === 'Escape') {
      setOpen(false)
    }
  }

  const showList = open && query.trim() && people.length > 0

  return (
    <div className="searchbox-wrap" ref={boxRef}>
      <form className={`searchbox ${size === 'lg' ? 'searchbox-lg' : ''}`} role="search" onSubmit={submit}>
        <Search className="searchbox-icon" size={size === 'lg' ? 22 : 18} aria-hidden="true" />
        <input
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
            setActive(-1)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder="Найти товар, услугу или человека"
          aria-label="Поиск"
          aria-expanded={Boolean(showList)}
          aria-controls="search-people"
          autoComplete="off"
          autoFocus={autoFocus}
          enterKeyHint="search"
        />
        <Link to="/search/image" className="searchbox-camera" title="Искать по фото" aria-label="Искать по фото">
          <Camera size={size === 'lg' ? 22 : 18} />
        </Link>
        {size === 'lg' && (
          <button type="submit" className="btn btn-primary btn-lg searchbox-submit">
            Найти
          </button>
        )}
      </form>

      {showList && (
        <div className="search-people" id="search-people" role="listbox" aria-label="Люди">
          <span className="search-people-title">Люди</span>
          {people.map((profile, index) => (
            <button
              type="button"
              key={profile.id}
              role="option"
              aria-selected={index === active}
              className={`search-person ${index === active ? 'is-active' : ''}`}
              onMouseEnter={() => setActive(index)}
              onClick={() => goToProfile(profile)}
            >
              <Avatar src={profile.avatar} name={profile.full_name || profile.username} size={40} />
              <span>
                <strong>
                  @{profile.username} {profile.is_verified && <VerifiedBadge size={14} />}
                </strong>
                <small>
                  {profile.full_name}
                  {profile.account_type !== 'customer' && ` · ${ACCOUNT_TYPES[profile.account_type]?.label}`}
                </small>
              </span>
            </button>
          ))}
          <button type="button" className="search-people-all" onClick={goToResults}>
            Все результаты для «{query.trim()}»
          </button>
        </div>
      )}
    </div>
  )
}

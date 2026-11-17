import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Eye, Heart, MessageSquare, Star, UserPlus } from 'lucide-react'
import { profilesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import { PageLoader } from './ui/Feedback'
import { plural } from '../utils/format'

const PERIODS = [
  [7, '7 дней'],
  [30, '30 дней'],
  [90, '90 дней'],
]

const dayFormat = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'short' })
const shortDay = (iso) => dayFormat.format(new Date(iso))

function Tile({ icon: Icon, label, value }) {
  return (
    <div className="stat-tile">
      <span className="stat-tile-label">
        <Icon size={15} /> {label}
      </span>
      <strong>{value.toLocaleString('ru-RU')}</strong>
    </div>
  )
}

// Просмотры по дням: одна серия, столбики, подсказка при наведении
function ViewsChart({ daily }) {
  const [hover, setHover] = useState(null)
  const max = Math.max(1, ...daily.map((day) => day.views))
  const active = hover !== null ? daily[hover] : null

  return (
    <figure className="views-chart">
      <figcaption className="views-chart-title">Просмотры по дням</figcaption>
      <div className="views-chart-tooltip" aria-live="polite">
        {active ? (
          <>
            <strong>{shortDay(active.date)}</strong> · {active.views} {plural(active.views, 'просмотр', 'просмотра', 'просмотров')}
            {active.likes > 0 && ` · ❤ ${active.likes}`}
            {active.favorites > 0 && ` · ★ ${active.favorites}`}
          </>
        ) : (
          <span className="muted">Наведите на столбик</span>
        )}
      </div>
      <div className="views-chart-plot" role="img" aria-label={`График просмотров, максимум ${max} за день`}>
        <span className="views-chart-max">{max}</span>
        {daily.map((day, index) => (
          <button
            type="button"
            key={day.date}
            className={`views-chart-col ${hover === index ? 'is-active' : ''}`}
            onMouseEnter={() => setHover(index)}
            onMouseLeave={() => setHover(null)}
            onFocus={() => setHover(index)}
            onBlur={() => setHover(null)}
            aria-label={`${shortDay(day.date)}: ${day.views} просмотров`}
          >
            <span className="views-chart-bar" style={{ height: `${(day.views / max) * 100}%` }} />
          </button>
        ))}
      </div>
      <div className="views-chart-axis">
        <span>{shortDay(daily[0].date)}</span>
        <span>{shortDay(daily[daily.length - 1].date)}</span>
      </div>
      <details className="views-chart-table">
        <summary>Показать таблицей</summary>
        <table>
          <thead>
            <tr>
              <th>День</th>
              <th>Просмотры</th>
              <th>Лайки</th>
              <th>В избранное</th>
              <th>Комментарии</th>
            </tr>
          </thead>
          <tbody>
            {[...daily].reverse().map((day) => (
              <tr key={day.date}>
                <td>{shortDay(day.date)}</td>
                <td>{day.views}</td>
                <td>{day.likes}</td>
                <td>{day.favorites}</td>
                <td>{day.comments}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}

// Вкладка «Статистика» в своём профиле продавца
export default function StatsPanel() {
  const [days, setDays] = useState(30)
  const { data, loading } = useAsync(() => profilesApi.stats(days), [days])

  return (
    <div className="stats-panel">
      <div className="tabs stats-periods" role="tablist" aria-label="Период">
        {PERIODS.map(([value, label]) => (
          <button
            key={value}
            role="tab"
            aria-selected={days === value}
            className={`tab ${days === value ? 'is-active' : ''}`}
            onClick={() => setDays(value)}
          >
            {label}
          </button>
        ))}
      </div>

      {loading || !data ? (
        <PageLoader />
      ) : (
        <>
          <div className="stat-tiles">
            <Tile icon={Eye} label="Просмотры" value={data.totals.views} />
            <Tile icon={Heart} label="Лайки" value={data.totals.likes} />
            <Tile icon={Star} label="В избранное" value={data.totals.favorites} />
            <Tile icon={MessageSquare} label="Комментарии" value={data.totals.comments} />
            <Tile icon={UserPlus} label="Новые подписчики" value={data.totals.new_followers} />
          </div>
          <p className="muted text-sm">
            Объявлений: {data.totals.listings}, продано: {data.totals.sold}, просмотров за всё время:{' '}
            {data.totals.views_all_time.toLocaleString('ru-RU')}
          </p>

          <ViewsChart daily={data.daily} />

          {data.top.length > 0 && (
            <section>
              <h3 className="detail-section-title">Самые просматриваемые</h3>
              <ol className="stats-top">
                {data.top.map((item) => (
                  <li key={`${item.type}-${item.id}`}>
                    <Link to={`/${item.type === 'product' ? 'products' : 'services'}/${item.id}`}>{item.title}</Link>
                    <span className="muted">
                      <Eye size={14} /> {item.views_count}
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          )}
        </>
      )}
    </div>
  )
}

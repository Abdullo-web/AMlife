import { SORT_OPTIONS } from './ListingFilters'
import { plural } from '../utils/format'

// Над результатами: количество и сортировка (на десктопе)
export default function ResultsToolbar({ count, loading, params, setParams, words }) {
  const text = loading ? 'Загружаем…' : `${count} ${plural(count, ...words)}`

  return (
    <>
      <div className="results-toolbar">
        <span>{text}</span>
        <select
          className="select"
          value={params.ordering || ''}
          onChange={(event) => setParams({ ordering: event.target.value })}
          aria-label="Сортировка"
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
      <p className="results-count-mobile">{text}</p>
    </>
  )
}

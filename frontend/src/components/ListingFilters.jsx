import { useEffect, useState } from 'react'
import { SlidersHorizontal, X } from 'lucide-react'
import Button from './ui/Button'
import Field from './ui/Field'
import { categoriesApi } from '../api'
import { useAsync } from '../hooks/useAsync'
import './ListingFilters.css'

export const SORT_OPTIONS = [
  { value: '', label: 'Сначала новые' },
  { value: 'price', label: 'Сначала дешевле' },
  { value: '-price', label: 'Сначала дороже' },
  { value: '-views_count', label: 'Популярные' },
]

/*
  Фильтры товаров и услуг. Значения берутся из адреса страницы и туда же пишутся.
  На телефоне открываются отдельной панелью по кнопке "Фильтры".
*/
export default function ListingFilters({ params, setParams, countKey = 'products_count' }) {
  const { data: categories } = useAsync(() => categoriesApi.list(), [])
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState(params)

  useEffect(() => setDraft(params), [params])

  const activeCount = ['category', 'city', 'price_min', 'price_max'].filter((key) => params[key]).length

  function apply(event) {
    event.preventDefault()
    setParams({
      city: draft.city?.trim(),
      price_min: draft.price_min,
      price_max: draft.price_max,
    })
    setOpen(false)
  }

  function reset() {
    setParams({ category: '', city: '', price_min: '', price_max: '' })
    setOpen(false)
  }

  const change = (key) => (event) => setDraft({ ...draft, [key]: event.target.value })

  return (
    <>
      <div className="filters-mobile-bar">
        <Button icon={<SlidersHorizontal size={18} />} onClick={() => setOpen(true)}>
          Фильтры{activeCount > 0 && <span className="filters-count">{activeCount}</span>}
        </Button>
        <select
          className="select filters-sort"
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

      <aside className={`filters ${open ? 'is-open' : ''}`} aria-label="Фильтры">
        <div className="filters-backdrop" onClick={() => setOpen(false)} />
        <form className="filters-panel" onSubmit={apply}>
          <div className="filters-head">
            <h2>Фильтры</h2>
            <button type="button" className="icon-link filters-close" aria-label="Закрыть" onClick={() => setOpen(false)}>
              <X size={20} />
            </button>
          </div>

          <div className="filters-group">
            <span className="field-label">Категория</span>
            <div className="filters-categories">
              <button
                type="button"
                className={`filters-category ${!params.category ? 'is-active' : ''}`}
                onClick={() => setParams({ category: '' })}
              >
                Все
              </button>
              {(categories || []).map((category) => (
                <button
                  type="button"
                  key={category.id}
                  className={`filters-category ${String(category.id) === params.category ? 'is-active' : ''}`}
                  onClick={() => setParams({ category: category.id })}
                >
                  {category.name}
                  <span>{category[countKey]}</span>
                </button>
              ))}
            </div>
          </div>

          <Field label="Город">
            <input className="input" value={draft.city || ''} onChange={change('city')} placeholder="Например, Dushanbe" />
          </Field>

          <div className="filters-group">
            <span className="field-label">Цена, сомони</span>
            <div className="filters-price">
              <input
                className="input"
                type="number"
                min="0"
                inputMode="decimal"
                placeholder="от"
                aria-label="Цена от"
                value={draft.price_min || ''}
                onChange={change('price_min')}
              />
              <input
                className="input"
                type="number"
                min="0"
                inputMode="decimal"
                placeholder="до"
                aria-label="Цена до"
                value={draft.price_max || ''}
                onChange={change('price_max')}
              />
            </div>
          </div>

          <div className="filters-actions">
            <Button type="submit" variant="primary" block>
              Показать
            </Button>
            {activeCount > 0 && (
              <Button variant="ghost" block onClick={reset}>
                Сбросить
              </Button>
            )}
          </div>
        </form>
      </aside>
    </>
  )
}

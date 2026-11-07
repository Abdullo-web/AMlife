import { useState } from 'react'
import { Camera, ImageOff, RefreshCw, Search } from 'lucide-react'
import ImageInput from '../components/ui/ImageInput'
import Button from '../components/ui/Button'
import ItemCard from '../components/cards/ItemCard'
import { Alert, EmptyState } from '../components/ui/Feedback'
import { imageSearchApi } from '../api'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { errorMessage } from '../utils/errors'
import { plural } from '../utils/format'

const TYPES = [
  { value: '', label: 'Везде' },
  { value: 'product', label: 'Товары' },
  { value: 'service', label: 'Услуги' },
  { value: 'post', label: 'Публикации' },
]

function ResultCard({ item, best }) {
  // Полоска показывает сходство относительно лучшего результата.
  // Это оценка модели CLIP, а не вероятность совпадения.
  const relative = best > 0 ? Math.max(4, Math.round((item.similarity / best) * 100)) : 0

  return (
    <ItemCard type={item.type} item={item}>
      <span className="result-score" title={`Оценка сходства модели: ${item.similarity}. Это не вероятность совпадения.`}>
        <span className="result-score-bar">
          <span style={{ width: `${relative}%` }} />
        </span>
        сходство {item.similarity.toFixed(2)}
      </span>
    </ItemCard>
  )
}

export default function ImageSearchPage() {
  useDocumentTitle('Поиск по фото')
  const [file, setFile] = useState(null)
  const [type, setType] = useState('')
  const [fileError, setFileError] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [searching, setSearching] = useState(false)

  async function search() {
    if (!file) {
      setFileError('Сначала выберите фото')
      return
    }
    setSearching(true)
    setError('')
    try {
      setResult(await imageSearchApi.search(file, type))
    } catch (err) {
      setResult(null)
      setError(errorMessage(err))
    } finally {
      setSearching(false)
    }
  }

  const best = result?.results[0]?.similarity || 0

  return (
    <div className="page container">
      <div className="page-head">
        <div>
          <h1>Поиск по фото</h1>
          <p>Загрузите снимок вещи — найдём похожие объявления</p>
        </div>
      </div>

      <div className="image-search">
        <div className="image-search-side">
          <ImageInput value={file} onChange={setFile} onError={setFileError} maxMb={10} />
          {fileError && <span className="field-error">{fileError}</span>}

          <div className="scroll-row" role="group" aria-label="Где искать">
            {TYPES.map((option) => (
              <button
                key={option.value}
                type="button"
                className={`chip ${type === option.value ? 'is-active' : ''}`}
                onClick={() => setType(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>

          <Button variant="primary" size="lg" block icon={<Search size={20} />} loading={searching} onClick={search}>
            Найти похожие
          </Button>
        </div>

        <div aria-live="polite">
          {error && <Alert type="error">{error}</Alert>}

          {!result && !error && (
            <EmptyState
              icon={Camera}
              title="Здесь появятся похожие объявления"
              text="Подойдёт фото с телефона или картинка из интернета: JPEG, PNG или WEBP до 10 MB."
            />
          )}

          {result && (
            <>
              {!result.complete && (
                <div style={{ marginBottom: 'var(--space-5)' }}>
                  <Alert type="warning">
                    Ещё {result.pending} {plural(result.pending, 'фото обрабатывается', 'фото обрабатываются', 'фото обрабатываются')} и
                    пока не участвуют в поиске.{' '}
                    <button type="button" className="text-link" onClick={search}>
                      <RefreshCw size={13} style={{ verticalAlign: -2 }} /> Повторить поиск
                    </button>
                  </Alert>
                </div>
              )}

              {result.results.length === 0 ? (
                <EmptyState icon={ImageOff} title="Похожих не нашлось" text="Попробуйте другое фото или поищите везде." />
              ) : (
                <>
                  <p className="muted text-sm" style={{ marginBottom: 'var(--space-4)' }}>
                    Самые похожие — первыми
                  </p>
                  <div className="grid-products image-search-results">
                    {result.results.map((item) => (
                      <ResultCard key={`${item.type}-${item.id}`} item={item} best={best} />
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}

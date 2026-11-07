import { useEffect, useRef, useState } from 'react'
import { ImagePlus, X } from 'lucide-react'
import { ALLOWED_IMAGE_TYPES, MAX_IMAGE_MB } from '../../config'

/*
  Выбор фото: перетащить или нажать. Показывает превью и проверяет
  формат и размер ещё до отправки на сервер.

  <ImageInput value={file} current={product.image} onChange={setFile} error={errors.image} />
*/
export default function ImageInput({ value, current, onChange, onError, round = false, maxMb = MAX_IMAGE_MB }) {
  const inputRef = useRef(null)
  const [preview, setPreview] = useState(null)
  const [dragging, setDragging] = useState(false)

  useEffect(() => {
    if (!value) {
      setPreview(null)
      return undefined
    }
    const url = URL.createObjectURL(value)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [value])

  function pick(file) {
    if (!file) return
    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      onError?.('Подойдут только JPEG, PNG или WEBP.')
      return
    }
    if (file.size > maxMb * 1024 * 1024) {
      onError?.(`Файл больше ${maxMb} MB. Выберите фото поменьше.`)
      return
    }
    onError?.('')
    onChange(file)
  }

  const shown = preview || current

  return (
    <div
      className={`image-input ${round ? 'is-round' : ''} ${dragging ? 'is-dragging' : ''} ${shown ? 'has-image' : ''}`}
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        pick(event.dataTransfer.files[0])
      }}
    >
      <button type="button" className="image-input-area" onClick={() => inputRef.current?.click()}>
        {shown ? (
          <img src={shown} alt="Выбранное фото" />
        ) : (
          <span className="image-input-empty">
            <ImagePlus size={28} />
            <strong>Добавить фото</strong>
            {!round && <span>Перетащите сюда или нажмите. JPEG, PNG, WEBP до {maxMb} MB</span>}
          </span>
        )}
      </button>

      {value && (
        <button type="button" className="image-input-clear" aria-label="Убрать выбранное фото" onClick={() => onChange(null)}>
          <X size={16} />
        </button>
      )}

      <input
        ref={inputRef}
        type="file"
        accept={ALLOWED_IMAGE_TYPES.join(',')}
        hidden
        onChange={(event) => {
          pick(event.target.files[0])
          event.target.value = ''
        }}
      />
    </div>
  )
}

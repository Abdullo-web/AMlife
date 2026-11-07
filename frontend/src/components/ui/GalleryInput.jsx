import { useEffect, useRef, useState } from 'react'
import { ImagePlus, X } from 'lucide-react'
import { ALLOWED_IMAGE_TYPES, MAX_IMAGE_MB } from '../../config'

/*
  Дополнительные фото объявления: уже загруженные (current) и новые (files).
  Новые отправляются после сохранения объявления.

  <GalleryInput current={product.images} files={files} onFilesChange={setFiles}
                onRemoveCurrent={(photo) => ...} max={9} />
*/
export default function GalleryInput({ current = [], files, onFilesChange, onRemoveCurrent, onError, max = 9 }) {
  const inputRef = useRef(null)
  const [previews, setPreviews] = useState([])

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file))
    setPreviews(urls)
    return () => urls.forEach((url) => URL.revokeObjectURL(url))
  }, [files])

  const left = max - current.length - files.length

  function pick(list) {
    const picked = []
    for (const file of Array.from(list)) {
      if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
        onError?.('Подойдут только JPEG, PNG или WEBP.')
        continue
      }
      if (file.size > MAX_IMAGE_MB * 1024 * 1024) {
        onError?.(`Файл «${file.name}» больше ${MAX_IMAGE_MB} MB.`)
        continue
      }
      picked.push(file)
    }
    if (picked.length > left) onError?.(`Можно добавить ещё ${left} фото.`)
    else if (picked.length) onError?.('')
    onFilesChange([...files, ...picked.slice(0, Math.max(left, 0))])
  }

  return (
    <div className="gallery-input">
      {current.map((photo) => (
        <div key={`c${photo.id}`} className="gallery-input-item">
          <img src={photo.image} alt="" />
          <button type="button" aria-label="Удалить фото" onClick={() => onRemoveCurrent(photo)}>
            <X size={14} />
          </button>
        </div>
      ))}
      {previews.map((url, index) => (
        <div key={url} className="gallery-input-item is-new">
          <img src={url} alt="" />
          <button
            type="button"
            aria-label="Убрать фото"
            onClick={() => onFilesChange(files.filter((_, i) => i !== index))}
          >
            <X size={14} />
          </button>
        </div>
      ))}
      {left > 0 && (
        <button type="button" className="gallery-input-add" onClick={() => inputRef.current?.click()}>
          <ImagePlus size={22} />
          <span>Добавить</span>
          <small>ещё {left}</small>
        </button>
      )}
      <input
        ref={inputRef}
        type="file"
        accept={ALLOWED_IMAGE_TYPES.join(',')}
        multiple
        hidden
        onChange={(event) => {
          pick(event.target.files)
          event.target.value = ''
        }}
      />
    </div>
  )
}

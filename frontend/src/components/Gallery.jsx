import { useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import Photo from './ui/Photo'

/*
  Фото объявления: главное + дополнительные. Миниатюры снизу, стрелки по бокам.
  <Gallery main={product.image} images={product.images} alt={product.title} ratio="1 / 1" />
*/
export default function Gallery({ main, images = [], alt, ratio }) {
  const photos = [main, ...images.map((photo) => photo.image)].filter(Boolean)
  const [index, setIndex] = useState(0)
  const current = photos[Math.min(index, photos.length - 1)]

  if (photos.length <= 1) return <Photo src={current} alt={alt} ratio={ratio} className="detail-photo" eager />

  const go = (step) => setIndex((value) => (value + step + photos.length) % photos.length)

  return (
    <div className="gallery">
      <div className="gallery-main">
        <Photo src={current} alt={`${alt} — фото ${index + 1}`} ratio={ratio} className="detail-photo" eager />
        <button type="button" className="gallery-arrow is-prev" aria-label="Предыдущее фото" onClick={() => go(-1)}>
          <ChevronLeft size={22} />
        </button>
        <button type="button" className="gallery-arrow is-next" aria-label="Следующее фото" onClick={() => go(1)}>
          <ChevronRight size={22} />
        </button>
        <span className="gallery-counter">
          {index + 1} / {photos.length}
        </span>
      </div>
      <div className="gallery-thumbs" role="tablist" aria-label="Фото">
        {photos.map((src, i) => (
          <button
            type="button"
            key={src}
            role="tab"
            aria-selected={i === index}
            className={`gallery-thumb ${i === index ? 'is-active' : ''}`}
            onClick={() => setIndex(i)}
          >
            <img src={src} alt="" loading="lazy" />
          </button>
        ))}
      </div>
    </div>
  )
}

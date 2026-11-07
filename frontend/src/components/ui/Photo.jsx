import { useState } from 'react'
import { OrnamentMark } from './Ornament'

/*
  Фото объявления. Если фото нет или оно не загрузилось —
  аккуратная заглушка с орнаментом вместо пустого серого квадрата.
*/
export default function Photo({ src, alt = '', ratio = '4 / 3', className = '', eager = false }) {
  const [failed, setFailed] = useState(false)
  const showImage = src && !failed

  return (
    <div className={`photo ${className}`} style={{ aspectRatio: ratio }}>
      {showImage ? (
        <img
          src={src}
          alt={alt}
          loading={eager ? 'eager' : 'lazy'}
          decoding="async"
          onError={() => setFailed(true)}
        />
      ) : (
        <div className="photo-placeholder">
          <OrnamentMark size={56} light />
          <span>Без фото</span>
        </div>
      )}
    </div>
  )
}

import { initials } from '../../utils/format'

export default function Avatar({ src, name, size = 40, online }) {
  return (
    <span className="avatar-wrap" style={{ width: size, height: size }}>
      <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.38 }}>
        {src ? <img src={src} alt="" loading="lazy" /> : initials(name) || '?'}
      </span>
      {online !== undefined && (
        <span className={`avatar-status ${online ? 'is-online' : ''}`} title={online ? 'В сети' : 'Не в сети'} />
      )}
    </span>
  )
}

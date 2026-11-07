/*
  Розетки в духе сюзане — вышитых таджикских панно.
  Главный декоративный элемент сайта: hero, страница входа, фото-заглушки.
*/

function Rosette({ x, y, r, petals = 8, palette }) {
  const items = Array.from({ length: petals })

  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r={r} fill={palette.ring} />
      <circle r={r * 0.86} fill={palette.base} />
      {items.map((_, index) => (
        <path
          key={index}
          transform={`rotate(${(360 / petals) * index})`}
          d={`M0 ${-r * 0.8} C ${r * 0.3} ${-r * 0.55} ${r * 0.3} ${-r * 0.25} 0 ${-r * 0.12} C ${-r * 0.3} ${-r * 0.25} ${-r * 0.3} ${-r * 0.55} 0 ${-r * 0.8} Z`}
          fill={palette.petal}
        />
      ))}
      <circle r={r * 0.22} fill={palette.center} />
      <circle r={r * 0.09} fill={palette.base} />
    </g>
  )
}

const DARK = { ring: '#2a50b0', base: '#193379', petal: '#3d66cc', center: '#f0a04b' }
const DEEP = { ring: '#1e3f8f', base: '#13265a', petal: '#2a50b0', center: '#c9d5f2' }
const LIGHT = { ring: '#dfe6f7', base: '#eef2fb', petal: '#c9d5f2', center: '#f0a04b' }

// Большая композиция для hero-блока и страницы входа
export function OrnamentField({ className = '' }) {
  return (
    <svg className={className} viewBox="0 0 520 520" aria-hidden="true" focusable="false">
      <Rosette x={300} y={210} r={150} petals={12} palette={DARK} />
      <Rosette x={110} y={420} r={92} petals={8} palette={DEEP} />
      <Rosette x={470} y={450} r={70} petals={10} palette={DEEP} />
      <Rosette x={80} y={90} r={48} petals={8} palette={DEEP} />
      <Rosette x={505} y={40} r={40} petals={6} palette={DARK} />
      <Rosette x={260} y={480} r={30} petals={6} palette={DARK} />
    </svg>
  )
}

// Одна розетка: заглушка вместо фото, логотип
export function OrnamentMark({ size = 48, light = false }) {
  return (
    <svg width={size} height={size} viewBox="-50 -50 100 100" aria-hidden="true" focusable="false">
      <Rosette x={0} y={0} r={48} petals={8} palette={light ? LIGHT : DARK} />
    </svg>
  )
}

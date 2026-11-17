import { BadgeCheck } from 'lucide-react'

// Значок «Проверенный продавец» рядом с именем
export default function VerifiedBadge({ size = 18 }) {
  return (
    <span className="verified-badge" title="Проверенный продавец: документы проверены" aria-label="Проверенный продавец">
      <BadgeCheck size={size} fill="currentColor" stroke="#fff" />
    </span>
  )
}

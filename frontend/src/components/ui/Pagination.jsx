import { ChevronLeft, ChevronRight } from 'lucide-react'
import Button from './Button'

const PAGE_SIZE = 20

export default function Pagination({ page, count, pageSize = PAGE_SIZE, onChange }) {
  const pages = Math.ceil(count / pageSize)
  if (pages <= 1) return null

  return (
    <nav className="pagination" aria-label="Страницы">
      <Button icon={<ChevronLeft size={18} />} aria-label="Предыдущая страница" disabled={page <= 1} onClick={() => onChange(page - 1)} />
      <span className="pagination-info">
        {page} из {pages}
      </span>
      <Button icon={<ChevronRight size={18} />} aria-label="Следующая страница" disabled={page >= pages} onClick={() => onChange(page + 1)} />
    </nav>
  )
}

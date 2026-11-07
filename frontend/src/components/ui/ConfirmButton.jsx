import { useEffect, useState } from 'react'
import Button from './Button'

/*
  Кнопка для опасных действий: первое нажатие спрашивает подтверждение,
  второе — выполняет. Через 4 секунды возвращается в обычный вид.
*/
export default function ConfirmButton({ onConfirm, children, confirmText = 'Точно удалить?', ...props }) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!asking) return undefined
    const timer = setTimeout(() => setAsking(false), 4000)
    return () => clearTimeout(timer)
  }, [asking])

  async function handleClick() {
    if (!asking) {
      setAsking(true)
      return
    }
    setBusy(true)
    try {
      await onConfirm()
    } finally {
      setBusy(false)
      setAsking(false)
    }
  }

  return (
    <Button variant="danger" loading={busy} onClick={handleClick} {...props}>
      {asking ? confirmText : children}
    </Button>
  )
}

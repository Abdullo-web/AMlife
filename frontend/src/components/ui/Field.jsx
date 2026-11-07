import { cloneElement, useId } from 'react'

/*
  Поле формы с подписью, подсказкой и ошибкой.

  <Field label="Название" required error={errors.title}>
    <input className="input" ... />
  </Field>

  id для связи подписи и поля подставляется сам.
  Если поле составное (например, пароль с кнопкой "показать"), передайте
  controlId — id самого <input> внутри. Тогда подпись привяжется к нему.
*/
export default function Field({ label, required, hint, error, children, className = '', controlId }) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(' ') || undefined

  const control = controlId
    ? children
    : cloneElement(children, {
        id: children.props.id || id,
        required: children.props.required ?? required,
        'aria-invalid': error ? true : undefined,
        'aria-describedby': describedBy,
      })
  const labelFor = controlId || control.props.id

  return (
    <div className={`field ${error ? 'has-error' : ''} ${className}`}>
      {label && (
        <label className="field-label" htmlFor={labelFor}>
          {label}
          {required && <span className="required" aria-hidden="true">*</span>}
        </label>
      )}
      {control}
      {hint && !error && (
        <span className="field-hint" id={hintId}>
          {hint}
        </span>
      )}
      {error && (
        <span className="field-error" id={errorId} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}

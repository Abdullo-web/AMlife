import { cleanUsername } from '../../utils/format'

/*
  Имя пользователя как в Instagram: @ уже стоит, буквы сразу маленькие,
  можно только латинские буквы, цифры, точку и _ (до 30 символов).

  <Field label="Имя пользователя" error={errors.username}>
    <UsernameInput value={username} onChange={setUsername} />
  </Field>
*/
export default function UsernameInput({ value, onChange, ...props }) {
  return (
    <div className="prefix-input prefix-at">
      <span className="input-prefix" aria-hidden="true">@</span>
      <input
        className="input"
        autoComplete="username"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        maxLength={30}
        {...props}
        value={value}
        onChange={(event) => onChange(cleanUsername(event.target.value))}
      />
    </div>
  )
}

import { formatPhoneLocal, phoneDigits } from '../../utils/format'

/*
  Телефон Таджикистана: +992 уже стоит, вводятся только 9 цифр.

  <Field label="Телефон" error={errors.phone}>
    <PhoneInput value={digits} onChange={setDigits} />
  </Field>

  value / onChange — только 9 цифр ('900123456'). На сервер: '+992' + value.
  Лишние цифры не вводятся; при вставке '+992 900 12 34 56' код страны отрезается.
*/
export default function PhoneInput({ value, onChange, ...props }) {
  return (
    <div className="phone-input">
      <span className="phone-prefix" aria-hidden="true">+992</span>
      <input
        className="input"
        type="tel"
        inputMode="numeric"
        autoComplete="tel-national"
        placeholder="900 00 00 00"
        aria-label={props['aria-label'] || 'Номер телефона, 9 цифр после +992'}
        {...props}
        value={formatPhoneLocal(value)}
        onChange={(event) => onChange(phoneDigits(event.target.value))}
      />
    </div>
  )
}

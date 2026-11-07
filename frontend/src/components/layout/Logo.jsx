import { Link } from 'react-router-dom'
import { OrnamentMark } from '../ui/Ornament'
import { APP_NAME } from '../../config'

export default function Logo({ light = false }) {
  return (
    <Link to="/" className={`logo ${light ? 'logo-light' : ''}`} aria-label={`${APP_NAME}, на главную`}>
      <OrnamentMark size={30} />
      <span>{APP_NAME}</span>
    </Link>
  )
}

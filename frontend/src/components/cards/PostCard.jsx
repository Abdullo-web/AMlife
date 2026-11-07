import { Link } from 'react-router-dom'
import { Heart, MessageSquare } from 'lucide-react'
import Avatar from '../ui/Avatar'
import Photo from '../ui/Photo'
import { timeAgo } from '../../utils/format'
import './cards.css'

export default function PostCard({ post }) {
  return (
    <Link to={`/posts/${post.id}`} className="post-card">
      {post.image && <Photo src={post.image} alt={post.title} ratio="16 / 10" />}

      <div className="post-card-body">
        <div className="post-card-author">
          <Avatar name={post.author} size={30} />
          <span>
            <strong>{post.author}</strong>
            <small>{timeAgo(post.created_at)}</small>
          </span>
        </div>

        <h3 className="post-card-title">{post.title}</h3>
        {!post.image && <p className="post-card-text">{post.description}</p>}

        <div className="post-card-stats">
          <span className={post.is_liked ? 'is-liked' : ''}>
            <Heart size={16} fill={post.is_liked ? 'currentColor' : 'none'} /> {post.likes_count}
          </span>
          <span>
            <MessageSquare size={16} /> {post.comments_count}
          </span>
        </div>
      </div>
    </Link>
  )
}

export function PostCardSkeleton() {
  return (
    <div className="post-card" aria-hidden="true">
      <div className="skeleton" style={{ aspectRatio: '16 / 10', borderRadius: 0 }} />
      <div className="post-card-body">
        <div className="skeleton" style={{ height: 30, width: 140, borderRadius: 999 }} />
        <div className="skeleton" style={{ height: 18, width: '80%' }} />
      </div>
    </div>
  )
}

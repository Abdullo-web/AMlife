import { MessagesSquare } from 'lucide-react'
import ConversationList from '../components/chat/ConversationList'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import '../components/chat/chat.css'

export default function ChatListPage() {
  useDocumentTitle('Сообщения')

  return (
    <div className="container">
      <div className="chat-page">
        <aside className="chat-sidebar">
          <h1>Сообщения</h1>
          <ConversationList />
        </aside>
        <div className="chat-main">
          <div className="chat-placeholder">
            <MessagesSquare size={40} strokeWidth={1.5} />
            <p>Выберите переписку слева</p>
          </div>
        </div>
      </div>
    </div>
  )
}

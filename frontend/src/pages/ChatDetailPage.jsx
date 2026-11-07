import { useCallback, useState } from 'react'
import { useParams } from 'react-router-dom'
import ConversationList from '../components/chat/ConversationList'
import ChatThread from '../components/chat/ChatThread'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import '../components/chat/chat.css'

export default function ChatDetailPage() {
  const { conversationId } = useParams()
  useDocumentTitle('Сообщения')
  // Новое сообщение в открытом чате — обновляем список слева (последнее сообщение, порядок)
  const [refreshKey, setRefreshKey] = useState(0)
  const onActivity = useCallback(() => setRefreshKey((key) => key + 1), [])

  return (
    <div className="container">
      <div className="chat-page is-thread">
        <aside className="chat-sidebar">
          <h1>Сообщения</h1>
          <ConversationList activeId={conversationId} refreshKey={refreshKey} />
        </aside>
        <div className="chat-main">
          <ChatThread key={conversationId} conversationId={conversationId} onActivity={onActivity} />
        </div>
      </div>
    </div>
  )
}

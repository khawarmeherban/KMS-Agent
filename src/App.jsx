import { useEffect, useRef, useState } from 'react'

// Sends one message to our own server, which talks to the model.
async function askAgent(message) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(body.error ?? 'The server did not answer. Is it running?')
  }
  return body.reply
}

export default function App() {
  const [messages, setMessages] = useState([]) // what the page shows
  const [draft, setDraft] = useState('') // what is typed in the box
  const [waiting, setWaiting] = useState(false)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, waiting])

  function addMessage(role, text) {
    setMessages((current) => [...current, { role, text }])
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const message = draft.trim()
    if (!message || waiting) return

    addMessage('user', message)
    setDraft('')
    setWaiting(true)
    try {
      addMessage('agent', await askAgent(message))
    } catch (error) {
      addMessage('error', error.message)
    } finally {
      setWaiting(false)
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  return (
    <main>
      <section className="chat-shell" aria-label="AI agent chat">
        <header className="chat-header">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M12 2.75 14.1 8l5.15 2.1L14.1 12.2 12 17.35l-2.1-5.15L4.75 10.1 9.9 8 12 2.75Z" />
                <path d="m18.2 15.2.95 2.35 2.35.95-2.35.95-.95 2.35-.95-2.35-2.35-.95 2.35-.95.95-2.35Z" />
              </svg>
            </div>
            <div>
              <h1>KMS Agent</h1>
              <p><span className="status-dot" /> Ready to help</p>
            </div>
          </div>
        </header>

        <div className="messages" aria-live="polite">
          {messages.length === 0 && (
            <div className="empty-state">
              <div className="empty-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <path d="M12 3.25 14.15 8.8l5.6 2.15-5.6 2.15L12 18.75l-2.15-5.65L4.25 10.95l5.6-2.15L12 3.25Z" />
                </svg>
              </div>
              <h2>How can I help you?</h2>
              <p>Ask a question or start a conversation.</p>
            </div>
          )}

          {messages.map((message, index) => (
            <div key={index} className={`message-row ${message.role}`}>
              {message.role !== 'user' && (
                <div className="avatar" aria-hidden="true">
                  <svg viewBox="0 0 24 24">
                    <path d="M12 3.25 14.15 8.8l5.6 2.15-5.6 2.15L12 18.75l-2.15-5.65L4.25 10.95l5.6-2.15L12 3.25Z" />
                  </svg>
                </div>
              )}
              <div className={`message ${message.role}`}>
                {message.text}
              </div>
            </div>
          ))}

          {waiting && (
            <div className="message-row agent">
              <div className="avatar" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <path d="M12 3.25 14.15 8.8l5.6 2.15-5.6 2.15L12 18.75l-2.15-5.65L4.25 10.95l5.6-2.15L12 3.25Z" />
                </svg>
              </div>
              <div className="message agent typing" aria-label="Agent is typing">
                <span />
                <span />
                <span />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <textarea
            aria-label="Your message"
            placeholder="Message AI Agent..."
            rows="1"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            autoFocus
          />
          <button type="submit" disabled={waiting || !draft.trim()} aria-label="Send message">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="m5 12 14-7-4.5 14-3-5.5L5 12Zm6.5 1.5L19 5" />
            </svg>
          </button>
        </form>
      </section>
    </main>
  )
}

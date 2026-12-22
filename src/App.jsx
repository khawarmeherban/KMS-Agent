import { useState } from 'react'

async function askAgent(message, onEvent) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error ?? 'The server did not answer. Is it running?')
  }

  if (!response.body) {
    throw new Error('The server did not return a response stream.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  function handleLine(line) {
    if (!line.trim()) return
    const event = JSON.parse(line)
    if (event.type === 'error') throw new Error(event.error)
    onEvent(event)
  }

  while (true) {
    const { done, value } = await reader.read()
    buffer += decoder.decode(value, { stream: !done })
    const lines = buffer.split('\n')
    buffer = lines.pop()
    lines.forEach(handleLine)
    if (done) break
  }
  handleLine(buffer)
}

export default function App() {
  const [messages, setMessages] = useState([]) // what the page shows
  const [draft, setDraft] = useState('') // what is typed in the box
  const [waiting, setWaiting] = useState(false)

  function addMessage(role, text) {
    setMessages((current) => [...current, { role, text }])
  }

  function appendAgentText(text) {
    setMessages((current) => {
      const last = current[current.length - 1]
      if (last?.role !== 'agent') {
        return [...current, { role: 'agent', text }]
      }
      return [...current.slice(0, -1), { ...last, text: last.text + text }]
    })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const message = draft.trim()
    if (!message || waiting) return

    addMessage('user', message)
    addMessage('agent', '')
    setDraft('')
    setWaiting(true)
    try {
      await askAgent(message, (item) => {
        if (item.type === 'token') appendAgentText(item.text)
        if (item.type === 'tool_start') {
          setMessages((current) => {
            const last = current[current.length - 1]
            const withoutEmptyAgent =
              last?.role === 'agent' && !last.text
                ? current.slice(0, -1)
                : current
            return [
              ...withoutEmptyAgent,
              { role: 'hint', text: `Using ${item.name}…` },
            ]
          })
        }
      })
    } catch (error) {
      setMessages((current) => {
        const last = current[current.length - 1]
        return last?.role === 'agent' && !last.text
          ? current.slice(0, -1)
          : current
      })
      addMessage('error', error.message)
    } finally {
      setWaiting(false)
    }
  }

  return (
    <main>
      <h1>AI agent</h1>

      <div className="messages" aria-live="polite">
        {messages.length === 0 && <p className="hint">Send a message to start.</p>}
        {messages.map((message, index) => (
          <p key={index} className={`message ${message.role}`}>
            {message.text}
          </p>
        ))}
        {waiting && <p className="hint">Waiting for the model…</p>}
      </div>

      <form onSubmit={handleSubmit}>
        <input
          aria-label="Your message"
          placeholder="Type a message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          autoFocus
        />
        <button disabled={waiting}>Send</button>
      </form>
    </main>
  )
}

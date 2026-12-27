// chat with the movie assistant (POST /chat): our search finds candidates, the AI picks from them
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../api'
import { useAuth } from '../auth'
import MovieGrid from '../components/MovieGrid'
import { Empty, PageTitle } from '../components/Status'

export default function Chat() {
  const { user } = useAuth()
  const [messages, setMessages] = useState([])   //[{role, content, movies?}]
  const [text, setText] = useState('')
  const [waiting, setWaiting] = useState(false)
  const bottom = useRef(null)

  useEffect(() => bottom.current?.scrollIntoView?.({ behavior: 'smooth' }), [messages, waiting])

  async function send(e) {
    e.preventDefault()
    if (!text.trim() || waiting) return
    const history = [...messages, { role: 'user', content: text.trim() }]
    setMessages(history)
    setText('')
    setWaiting(true)
    try {
      const answer = await api.chat(history.map(({ role, content }) => ({ role, content })))
      setMessages([...history, { role: 'assistant', content: answer.reply, movies: answer.movies }])
    } catch (error) {
      setMessages([...history, { role: 'assistant', content: error.message, failed: true }])
    } finally {
      setWaiting(false)
    }
  }

  if (!user) {
    return (
      <section>
        <PageTitle title="Chat" subtitle="Ask for movies in plain words, and follow up." />
        <Empty><Link to="/login" className="text-brand-400 underline">Log in</Link> to chat with the movie assistant.</Empty>
      </section>
    )
  }

  return (
    <section className="flex min-h-[70vh] flex-col">
      <PageTitle title="Chat" subtitle='Try "a dark superhero movie", then "something lighter".' />

      <div className="flex-1 space-y-4">
        {messages.length === 0 && <Empty>Ask me for a movie to start.</Empty>}
        {messages.map((message, i) => (
          <div key={i} className={message.role === 'user' ? 'flex justify-end' : ''}>
            <div className={`max-w-3xl rounded-2xl px-4 py-3 ${message.role === 'user' ? 'bg-brand-500 text-zinc-950' : message.failed ? 'bg-red-500/10 text-red-300' : 'bg-zinc-900 ring-1 ring-white/5'}`}>
              <p className="whitespace-pre-wrap">{message.content}</p>
              {message.movies?.length > 0 && <div className="mt-4"><MovieGrid movies={message.movies} /></div>}
            </div>
          </div>
        ))}
        {waiting && <p className="text-zinc-500">Thinking...</p>}
        <div ref={bottom} />
      </div>

      <form onSubmit={send} className="sticky bottom-0 mt-6 flex gap-2 bg-zinc-950 py-4">
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask for a movie..."
          className="flex-1 rounded-xl bg-zinc-900 px-4 py-3 ring-1 ring-white/10 outline-none placeholder:text-zinc-500 focus:ring-brand-500"
        />
        <button disabled={waiting} className="rounded-xl bg-brand-500 px-5 font-semibold text-zinc-950 hover:bg-brand-400 disabled:opacity-50">Send</button>
      </form>
    </section>
  )
}

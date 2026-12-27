// describe what you want -> matching movies (GET /search, meaning + words)
import { useState } from 'react'

import { api } from '../api'
import MovieGrid from '../components/MovieGrid'
import { Empty, ErrorBox, PageTitle, Spinner } from '../components/Status'

const EXAMPLES = ['robots taking over the world', 'shark attacks a beach town', 'toys that come alive', 'a heist with a clever twist']

export default function Describe() {
  const [text, setText] = useState('')
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function search(query) {
    if (query.trim().length < 2) return
    setText(query)
    setLoading(true)
    setError('')
    try {
      setResults((await api.describe(query)).results)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <PageTitle title="Describe a movie" subtitle="Say what you feel like watching. Search understands meaning, not just exact words." />

      <form onSubmit={(e) => { e.preventDefault(); search(text) }} className="flex gap-2">
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. a sad space movie about a father and daughter"
          className="flex-1 rounded-xl bg-zinc-900 px-4 py-3 ring-1 ring-white/10 outline-none placeholder:text-zinc-500 focus:ring-brand-500"
        />
        <button className="rounded-xl bg-brand-500 px-5 font-semibold text-zinc-950 hover:bg-brand-400 disabled:opacity-50" disabled={loading}>
          Search
        </button>
      </form>

      <div className="mt-3 flex flex-wrap gap-2">
        {EXAMPLES.map((example) => (
          <button key={example} onClick={() => search(example)} className="rounded-full px-3 py-1.5 text-sm text-zinc-400 ring-1 ring-white/10 hover:text-white">
            {example}
          </button>
        ))}
      </div>

      <div className="mt-8">
        {error && <ErrorBox>{error}</ErrorBox>}
        {loading && <Spinner label="Searching... (the first search takes a few seconds)" />}
        {!loading && results && (results.length ? <MovieGrid movies={results} /> : <Empty>No matching movies. Try describing it another way.</Empty>)}
      </div>
    </section>
  )
}

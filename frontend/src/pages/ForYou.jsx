// personal picks from the hybrid model (GET /users/{id}/for-you), refreshed after every rating.
// "Explain my picks" asks the AI for a reason per movie (GET /users/{id}/for-you/explained)
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../api'
import { useAuth } from '../auth'
import MovieGrid from '../components/MovieGrid'
import { Empty, ErrorBox, PageTitle, Spinner } from '../components/Status'
import { useRatings } from '../useRatings'

export default function ForYou() {
  const { user, checking } = useAuth()
  const { list, version } = useRatings()
  const [picks, setPicks] = useState(null)
  const [error, setError] = useState('')
  const [explaining, setExplaining] = useState(false)

  useEffect(() => {
    if (!user) return
    setError('')
    api.forYou(user.id).then((data) => setPicks(data.recommendations)).catch((e) => setError(e.message))
  }, [user, version])

  async function explain() {
    setExplaining(true)
    setError('')
    try {
      setPicks((await api.explained(user.id, 5)).recommendations)
    } catch (e) {
      setError(e.message)
    } finally {
      setExplaining(false)
    }
  }

  if (checking) return <Spinner />
  if (!user) {
    return (
      <section>
        <PageTitle title="For you" subtitle="Personal picks based on the movies you rate." />
        <Empty><Link to="/login" className="text-brand-400 underline">Log in</Link> to rate movies and get personal picks.</Empty>
      </section>
    )
  }

  const liked = list.filter((r) => r.stars >= 4)
  return (
    <section>
      <PageTitle title="For you" subtitle="Rate movies anywhere in the app with the stars. Your picks update after every rating." />

      <div className="mb-6 flex flex-wrap items-center gap-3 text-sm text-zinc-400">
        <span>You've rated <b className="text-zinc-100">{list.length}</b> movies, liked <b className="text-zinc-100">{liked.length}</b>.</span>
        {picks?.length > 0 && (
          <button onClick={explain} disabled={explaining} className="rounded-lg px-3 py-1.5 text-brand-400 ring-1 ring-brand-500/40 hover:bg-brand-500/10 disabled:opacity-50">
            {explaining ? 'Asking the AI...' : '✨ Explain my picks'}
          </button>
        )}
      </div>

      {error && <div className="mb-4"><ErrorBox>{error}</ErrorBox></div>}
      {!picks && !error && <Spinner label="Finding movies for you..." />}
      {picks && (picks.length
        ? <MovieGrid movies={picks} />
        : <Empty>No picks yet. Find movies you love in <Link to="/" className="text-brand-400 underline">Discover</Link> and give them 4 or 5 stars.</Empty>)}
    </section>
  )
}

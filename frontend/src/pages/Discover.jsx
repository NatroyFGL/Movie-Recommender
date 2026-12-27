// type a title -> pick a movie -> 10 similar movies (GET /movies, then /movies/{id}/recommendations)
import { useEffect, useState } from 'react'

import { api } from '../api'
import MovieGrid from '../components/MovieGrid'
import { Empty, ErrorBox, PageTitle, Spinner } from '../components/Status'

export default function Discover() {
  const [query, setQuery] = useState('')
  const [matches, setMatches] = useState([])
  const [picked, setPicked] = useState(null)
  const [similar, setSimilar] = useState(null)
  const [error, setError] = useState('')

  //search titles 300 ms after the user stops typing
  useEffect(() => {
    const timer = setTimeout(() => {
      api.searchTitles(query).then((data) => setMatches(data.results)).catch((e) => setError(e.message))
    }, 300)
    return () => clearTimeout(timer)
  }, [query])

  useEffect(() => {
    if (!picked) return
    setSimilar(null)
    setError('')
    api.similar(picked.movie_id).then((data) => setSimilar(data.recommendations)).catch((e) => setError(e.message))
  }, [picked])

  return (
    <section>
      <PageTitle title="Find similar movies" subtitle="Pick a movie you like, and we'll find others with a similar story, cast and style." />

      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search a title, e.g. batman"
        className="w-full rounded-xl bg-zinc-900 px-4 py-3 text-base ring-1 ring-white/10 outline-none placeholder:text-zinc-500 focus:ring-brand-500"
      />

      <div className="mt-3 flex flex-wrap gap-2">
        {matches.map((movie) => (
          <button
            key={movie.movie_id}
            onClick={() => setPicked(movie)}
            className={`rounded-full px-3 py-1.5 text-sm ring-1 transition ${picked?.movie_id === movie.movie_id ? 'bg-brand-500 text-zinc-950 ring-brand-500' : 'ring-white/10 hover:ring-white/30'}`}
          >
            {movie.title}
          </button>
        ))}
        {matches.length === 0 && query && <span className="text-sm text-zinc-500">No titles match "{query}".</span>}
      </div>

      <div className="mt-8">
        {error && <ErrorBox>{error}</ErrorBox>}
        {!picked && !error && <Empty>Choose a movie above to see similar ones.</Empty>}
        {picked && !similar && !error && <Spinner label={`Finding movies like ${picked.title}...`} />}
        {similar && (
          <>
            <h2 className="mb-4 text-lg font-semibold">Because you picked <span className="text-brand-400">{picked.title}</span></h2>
            {similar.length ? <MovieGrid movies={similar} /> : <Empty>No similar movies found.</Empty>}
          </>
        )}
      </div>
    </section>
  )
}

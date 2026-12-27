// A responsive grid of movie cards. Shows stars to rate them when someone is logged in
import { useAuth } from '../auth'
import { useRatings } from '../useRatings'
import MovieCard from './MovieCard'

export default function MovieGrid({ movies }) {
  const { user } = useAuth()
  const { stars, rate } = useRatings()

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
      {movies.map((movie) => (
        <MovieCard
          key={movie.movie_id}
          movie={movie}
          stars={stars[movie.movie_id] || 0}
          onRate={user ? rate : undefined}
        />
      ))}
    </div>
  )
}

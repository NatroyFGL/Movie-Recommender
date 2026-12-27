// One movie: poster, title, optional match score, optional AI reason, optional stars to rate it
import StarRating from './StarRating'

export default function MovieCard({ movie, stars, onRate }) {
  return (
    <article className="group flex flex-col overflow-hidden rounded-xl bg-zinc-900 ring-1 ring-white/5 transition hover:-translate-y-1 hover:ring-brand-500/40">
      <div className="aspect-[2/3] overflow-hidden bg-zinc-800">
        <img
          src={movie.poster}
          alt={movie.title}
          loading="lazy"
          className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
        />
      </div>
      <div className="flex flex-1 flex-col gap-2 p-3">
        <h3 className="text-sm font-semibold leading-snug">{movie.title}</h3>
        {movie.reason && (
          <p className="text-xs leading-relaxed text-zinc-400">
            {movie.reason}
            {movie.because_you_liked && (
              <span className="mt-1 block text-brand-400">because you liked {movie.because_you_liked}</span>
            )}
          </p>
        )}
        {onRate && (
          <div className="mt-auto pt-1">
            <StarRating value={stars} onRate={(value) => onRate(movie, value)} size="text-base" />
          </div>
        )}
      </div>
    </article>
  )
}

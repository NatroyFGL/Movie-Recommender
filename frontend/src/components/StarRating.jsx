// 5 clickable stars. value = current stars (0 = not rated yet)
import { useState } from 'react'

export default function StarRating({ value = 0, onRate, size = 'text-lg' }) {
  const [hover, setHover] = useState(0)
  const shown = hover || value

  return (
    <div className="flex" onMouseLeave={() => setHover(0)} role="group" aria-label="Rate this movie">
      {[1, 2, 3, 4, 5].map((stars) => (
        <button
          key={stars}
          type="button"
          aria-label={`${stars} star${stars > 1 ? 's' : ''}`}
          onMouseEnter={() => setHover(stars)}
          onClick={() => onRate(stars)}
          className={`${size} leading-none px-0.5 transition-colors ${stars <= shown ? 'text-brand-400' : 'text-zinc-600 hover:text-zinc-400'}`}
        >
          ★
        </button>
      ))}
    </div>
  )
}

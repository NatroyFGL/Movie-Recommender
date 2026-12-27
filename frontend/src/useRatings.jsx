// The logged-in user's ratings: {movie_id: stars}, shared by every page so the stars stay in sync
import { createContext, useCallback, useContext, useEffect, useState } from 'react'

import { api } from './api'
import { useAuth } from './auth'

const RatingsContext = createContext({ stars: {}, list: [], rate: () => {}, version: 0 })

export function RatingsProvider({ children }) {
  const { user } = useAuth()
  const [list, setList] = useState([])
  const [version, setVersion] = useState(0)   //goes up after every rating, so For you can refresh

  useEffect(() => {
    if (!user) {
      setList([])
      return
    }
    api.ratings(user.id).then(setList).catch(() => setList([]))
  }, [user])

  const rate = useCallback(async (movie, stars) => {
    await api.rate(user.id, movie.movie_id, stars)
    setList((old) => [...old.filter((r) => r.movie_id !== movie.movie_id), { movie_id: movie.movie_id, title: movie.title, stars }])
    setVersion((v) => v + 1)
  }, [user])

  const stars = Object.fromEntries(list.map((r) => [r.movie_id, r.stars]))
  return <RatingsContext.Provider value={{ stars, list, rate, version }}>{children}</RatingsContext.Provider>
}

export function useRatings() {
  return useContext(RatingsContext)
}

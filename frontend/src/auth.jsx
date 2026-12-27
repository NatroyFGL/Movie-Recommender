// Who is logged in, shared by every page.
//   logIn()  -> POST /auth/login -> token saved in localStorage -> GET /users/me
//   on page load: if a token is saved, ask /users/me who it belongs to (401 = expired, so log out)
import { createContext, useCallback, useContext, useEffect, useState } from 'react'

import { api, getToken, setToken } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))

  useEffect(() => {
    if (!getToken()) return
    api.me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setChecking(false))
  }, [])

  const logIn = useCallback(async (username, password) => {
    const { access_token } = await api.logIn(username, password)
    setToken(access_token)
    setUser(await api.me())
  }, [])

  const signUp = useCallback(async (username, password) => {
    await api.signUp(username, password)
    await logIn(username, password)
  }, [logIn])

  const logOut = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, checking, logIn, signUp, logOut }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}

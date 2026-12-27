// log in or sign up, then go back to the For you page
import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth'
import { ErrorBox } from '../components/Status'

export default function Login() {
  const { user, logIn, signUp } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/for-you" replace />

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await (mode === 'login' ? logIn(username, password) : signUp(username, password))
      navigate('/for-you')
    } catch (err) {
      setError(err.status === 401 ? 'Wrong username or password.' : err.message)
    } finally {
      setBusy(false)
    }
  }

  const input = 'w-full rounded-xl bg-zinc-900 px-4 py-3 ring-1 ring-white/10 outline-none focus:ring-brand-500'
  return (
    <section className="mx-auto max-w-sm py-10">
      <div className="mb-6 flex rounded-xl bg-zinc-900 p-1 ring-1 ring-white/10">
        {[['login', 'Log in'], ['signup', 'Sign up']].map(([value, label]) => (
          <button key={value} onClick={() => { setMode(value); setError('') }} className={`flex-1 rounded-lg py-2 text-sm font-medium ${mode === value ? 'bg-white/10' : 'text-zinc-400'}`}>
            {label}
          </button>
        ))}
      </div>

      <form onSubmit={submit} className="space-y-3">
        <input className={input} placeholder="Username" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required />
        <input className={input} placeholder="Password (8+ characters)" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required />
        {error && <ErrorBox>{error}</ErrorBox>}
        <button disabled={busy} className="w-full rounded-xl bg-brand-500 py-3 font-semibold text-zinc-950 hover:bg-brand-400 disabled:opacity-50">
          {busy ? 'Please wait...' : mode === 'login' ? 'Log in' : 'Create account'}
        </button>
      </form>
    </section>
  )
}

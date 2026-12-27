import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'

import { useAuth } from '../auth'

const LINKS = [
  { to: '/', label: 'Discover' },
  { to: '/describe', label: 'Describe' },
  { to: '/for-you', label: 'For you' },
  { to: '/chat', label: 'Chat' },
]

function linkClass({ isActive }) {
  return `rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? 'bg-white/10 text-white' : 'text-zinc-400 hover:text-white'}`
}

export default function Navbar() {
  const { user, logOut } = useAuth()
  const [open, setOpen] = useState(false)

  return (
    <nav className="sticky top-0 z-20 border-b border-white/5 bg-zinc-950/80 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
        <Link to="/" className="text-lg font-bold tracking-tight">
          🎬 <span className="text-brand-400">Movie</span>Rec
        </Link>

        <div className="hidden flex-1 gap-1 md:flex">
          {LINKS.map((link) => <NavLink key={link.to} to={link.to} end className={linkClass}>{link.label}</NavLink>)}
        </div>

        <div className="ml-auto flex items-center gap-3">
          {user ? (
            <>
              <span className="hidden text-sm text-zinc-400 sm:inline">Hi, <b className="text-zinc-100">{user.username}</b></span>
              <button onClick={logOut} className="rounded-lg px-3 py-2 text-sm text-zinc-400 ring-1 ring-white/10 hover:text-white">Log out</button>
            </>
          ) : (
            <Link to="/login" className="rounded-lg bg-brand-500 px-3 py-2 text-sm font-semibold text-zinc-950 hover:bg-brand-400">Log in</Link>
          )}
          <button className="rounded-lg p-2 text-zinc-400 md:hidden" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
        </div>
      </div>

      {open && (
        <div className="flex flex-col gap-1 border-t border-white/5 px-4 py-2 md:hidden">
          {LINKS.map((link) => <NavLink key={link.to} to={link.to} end className={linkClass} onClick={() => setOpen(false)}>{link.label}</NavLink>)}
        </div>
      )}
    </nav>
  )
}

// small helpers for loading, errors and empty states
export function Spinner({ label = 'Loading...' }) {
  return (
    <div className="flex items-center gap-3 py-10 text-zinc-400" role="status">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-zinc-600 border-t-brand-400" />
      {label}
    </div>
  )
}

export function ErrorBox({ children }) {
  return <p className="rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-500/30">{children}</p>
}

export function Empty({ children }) {
  return <p className="py-10 text-center text-zinc-500">{children}</p>
}

export function PageTitle({ title, subtitle }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
      {subtitle && <p className="mt-1 text-zinc-400">{subtitle}</p>}
    </header>
  )
}

import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Sparkles } from 'lucide-react'
import { useAuth } from '../auth'

const navItems = [
  { to: '/app', label: 'Dashboard', match: (path: string) => path === '/app' || path === '/app/dashboard' },
  { to: '/app/explore', label: 'Explore', match: (path: string) => path.startsWith('/app/explore') || path.startsWith('/app/opportunities/') },
  { to: '/app/recommendations', label: 'For you', match: (path: string) => path.startsWith('/app/recommendations') },
  { to: '/app/learning', label: 'Learning', match: (path: string) => path.startsWith('/app/learning') },
  { to: '/app/saved', label: 'Saved', match: (path: string) => path.startsWith('/app/saved') },
  { to: '/app/profile', label: 'Profile', match: (path: string) => path.startsWith('/app/profile') },
  { to: '/app/insights', label: 'Insights', match: (path: string) => path.startsWith('/app/insights') },
  { to: '/app/data-pulse', label: 'Data pulse', match: (path: string) => path.startsWith('/app/data-pulse') },
]

export function AppHeader() {
  const { session, signOut } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const fullName = session?.user.full_name ?? ''

  return <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/95 backdrop-blur-xl">
    <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-x-5 px-5 py-3 sm:min-h-[68px] sm:px-8 sm:py-0">
      <Link to="/app" className="flex shrink-0 items-center gap-2.5 font-display text-[17px] font-extrabold tracking-[-.6px] text-slate-900" aria-label="MATCHPOINT home"><span className="grid size-9 place-items-center rounded-xl bg-primary text-white"><Sparkles size={19} /></span>MATCH<span className="-ml-2 text-primary">POINT</span></Link>
      <div className="flex items-center gap-2 sm:gap-3"><span className="hidden max-w-32 truncate text-right text-xs font-semibold text-slate-700 lg:block">{fullName}</span><div aria-label={fullName} className="grid size-8 shrink-0 place-items-center rounded-full bg-[#e9e7fb] text-xs font-bold text-primary">{fullName.charAt(0).toUpperCase()}</div><button onClick={async () => { await signOut(); navigate('/auth', { replace: true }) }} className="shrink-0 text-[11px] font-semibold text-slate-400 hover:text-slate-700">Sign out</button></div>
      <nav aria-label="Main navigation" className="order-3 -mx-1 flex w-full items-center gap-1 overflow-x-auto px-1 pb-0.5 sm:order-none sm:w-auto sm:overflow-visible sm:pb-0">
        {navItems.map(item => {
          const active = item.match(location.pathname)
          return <Link key={item.to} to={item.to} aria-current={active ? 'page' : undefined} className={`shrink-0 rounded-lg px-3 py-2 text-[11px] transition sm:px-3.5 ${active ? 'bg-primary/8 font-semibold text-primary' : 'font-medium text-slate-500 hover:bg-slate-50 hover:text-primary'}`}>{item.label}</Link>
        })}
      </nav>
    </div>
  </header>
}

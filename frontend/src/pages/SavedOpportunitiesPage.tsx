import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BriefcaseBusiness, Bookmark, ExternalLink, MapPin, Sparkles, Trash2 } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { apiGet, apiWrite, type PagedResult, type SavedOpportunity } from '../api'

export function SavedOpportunitiesPage() {
  const { session, signOut } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const token = session?.access_token ?? ''
  const saved = useQuery({
    queryKey: ['saved-opportunities'],
    queryFn: ({ signal }) => apiGet<PagedResult<SavedOpportunity>>('users/me/saved?page=1&page_size=100', token, signal),
    enabled: !!token,
  })
  const remove = useMutation({
    mutationFn: (id: string) => apiWrite(`users/me/saved/${id}`, token, 'DELETE'),
    onSuccess: async (_, id) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['saved-opportunities'] }),
        queryClient.invalidateQueries({ queryKey: ['saved-status', id] }),
      ])
    },
  })

  return <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
    <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/90 backdrop-blur-xl">
      <div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between px-5 sm:px-8">
        <Link to="/app" className="flex items-center gap-2.5 font-display text-[17px] font-extrabold tracking-[-.6px] text-slate-900"><span className="grid size-9 place-items-center rounded-xl bg-primary text-white"><Sparkles size={19} /></span>MATCH<span className="-ml-2 text-primary">POINT</span></Link>
        <nav className="hidden items-center gap-1 sm:flex"><Link to="/app" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Explore</Link><Link to="/app/recommendations" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">For you</Link><Link to="/app/saved" className="rounded-lg bg-primary/8 px-4 py-2.5 text-xs font-semibold text-primary">Saved</Link><Link to="/app/profile" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Profile</Link><Link to="/app/insights" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Insights</Link></nav>
        <div className="flex items-center gap-3"><div className="hidden text-right sm:block"><p className="text-xs font-semibold text-slate-700">{session?.user.full_name}</p><p className="mt-0.5 text-[10px] text-slate-400">Career explorer</p></div><div className="grid size-9 place-items-center rounded-full bg-[#e9e7fb] text-xs font-bold text-primary">{session?.user.full_name.charAt(0).toUpperCase()}</div><button onClick={async () => { await signOut(); navigate('/auth', { replace: true }) }} className="text-[11px] font-semibold text-slate-400 hover:text-slate-700">Sign out</button></div>
      </div>
    </header>

    <main className="mx-auto max-w-[1120px] px-5 pb-16 pt-9 sm:px-8 sm:pt-12">
      <div className="mb-8 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div><div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary"><Bookmark size={13} />YOUR SHORTLIST</div><h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">Saved <span className="text-primary">opportunities.</span></h1><p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">Keep the roles you’re interested in close, then come back when you’re ready to apply.</p></div>
        <Link to="/app" className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-primary px-4 text-xs font-semibold text-white shadow-sm transition hover:bg-primary/90"><BriefcaseBusiness size={15} />Explore opportunities</Link>
      </div>
      <div className="mb-4 flex items-center justify-between"><div><h2 className="text-sm font-bold text-slate-800">Your saved list</h2><p className="mt-1 text-[10px] text-slate-400">{saved.data ? `${saved.data.total} ${saved.data.total === 1 ? 'opportunity' : 'opportunities'} saved` : 'Loading your shortlist…'}</p></div></div>

      {saved.isLoading && <div className="space-y-3">{[0, 1, 2].map(item => <div key={item} className="h-28 animate-pulse rounded-2xl bg-white" />)}</div>}
      {saved.isError && <div className="rounded-2xl border border-rose-100 bg-white p-6 text-sm text-rose-700">{saved.error.message}<button onClick={() => saved.refetch()} className="ml-3 font-semibold text-primary">Try again</button></div>}
      {!saved.isLoading && !saved.isError && saved.data?.items.length === 0 && <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center"><div className="mx-auto grid size-12 place-items-center rounded-2xl bg-secondary text-primary"><Bookmark size={20} /></div><h3 className="mt-4 text-sm font-bold text-slate-800">Your shortlist is ready</h3><p className="mx-auto mt-1 max-w-sm text-xs leading-5 text-slate-500">Save opportunities while browsing and they’ll show up here for easy follow-up.</p><Link to="/app" className="mt-5 inline-flex rounded-lg bg-primary px-4 py-2.5 text-xs font-semibold text-white">Find opportunities</Link></div>}
      <div className="space-y-3">{saved.data?.items.map(item => {
        const opportunity = item.opportunity
        return <article key={item.id} className="flex flex-col gap-4 rounded-2xl border border-white bg-white p-4 shadow-[0_14px_35px_-30px_rgba(30,41,80,.38)] sm:flex-row sm:items-center sm:px-5">
          <div className="grid size-11 shrink-0 place-items-center rounded-[14px] bg-primary/10 font-bold text-primary">{(opportunity?.organization || 'M').charAt(0).toUpperCase()}</div>
          <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h3 className="text-sm font-bold text-slate-800">{opportunity?.title ?? 'Opportunity details unavailable'}</h3>{item.canonical_id_shifted && <span className="rounded-full bg-amber-50 px-2 py-1 text-[9px] font-semibold text-amber-700">Listing updated</span>}</div><p className="mt-1 text-xs text-slate-500">{opportunity?.organization || opportunity?.primary_source_name || 'MATCHPOINT listing'}</p><div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[10px] text-slate-400"><span className="inline-flex items-center gap-1"><MapPin size={12} />{opportunity?.location?.display || 'Location not specified'}</span><span>Saved {new Date(item.saved_at).toLocaleDateString()}</span><span className="rounded-full bg-slate-50 px-2 py-1 font-medium text-slate-500">{item.application_status.replace(/[_-]+/g, ' ')}</span></div></div>
          <div className="flex shrink-0 items-center gap-2"><button onClick={() => remove.mutate(item.opportunity_id)} disabled={remove.isPending} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-[10px] font-semibold text-slate-500 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"><Trash2 size={13} />Remove</button>{opportunity && <Link to={`/app/opportunities/${item.opportunity_id}`} className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-[10px] font-semibold text-white transition hover:bg-primary/90">View details<ExternalLink size={12} /></Link>}</div>
        </article>
      })}</div>
      {saved.data?.has_next_page && <p className="mt-5 text-center text-xs text-slate-400">Showing the first 100 saved opportunities.</p>}
      {remove.isError && <p role="alert" className="mt-4 text-xs text-rose-600">{remove.error.message}</p>}
    </main>
  </div>
}

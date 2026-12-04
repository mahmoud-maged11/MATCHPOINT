import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ArrowUpRight, BriefcaseBusiness, Check, ChevronLeft, ChevronRight, CircleHelp, Compass, MapPin, RefreshCw, Sparkles, Target, UserRound, X } from 'lucide-react'
import { useAuth } from '../auth'
import { apiGet, type CareerProfile, type OpportunityFilters, type RecommendationFeed, type RecommendedOpportunity } from '../api'
import { Button } from '../components/ui/button'

type RecommendationFilters = { opportunity_type: string[]; work_mode: string[] }
const emptyFilters: RecommendationFilters = { opportunity_type: [], work_mode: [] }
const factorNames = [
  ['skills', 'Skills match'],
  ['career_interest', 'Career interests'],
  ['experience', 'Experience level'],
  ['location', 'Location'],
  ['work_mode', 'Work style'],
] as const

export function RecommendationsPage() {
  const navigate = useNavigate()
  const { session, signOut } = useAuth()
  const [page, setPage] = useState(1)
  const [filters, setFilters] = useState<RecommendationFilters>(emptyFilters)
  const [includeUnknown, setIncludeUnknown] = useState(false)
  const token = session?.access_token ?? ''
  const queryString = useMemo(() => {
    const query = new URLSearchParams({ page: String(page), page_size: '12', include_unknown_status: String(includeUnknown) })
    for (const [key, values] of Object.entries(filters)) for (const value of values) query.append(key, value)
    return query.toString()
  }, [page, filters, includeUnknown])

  const feedQuery = useQuery({
    queryKey: ['recommendations', queryString],
    queryFn: ({ signal }) => apiGet<RecommendationFeed>(`recommendations?${queryString}`, token, signal),
    enabled: !!token,
    placeholderData: previous => previous,
  })
  const profileQuery = useQuery({
    queryKey: ['career-profile'],
    queryFn: ({ signal }) => apiGet<CareerProfile>('users/me/profile', token, signal),
    enabled: !!token,
    staleTime: 60_000,
  })
  const filtersQuery = useQuery({
    queryKey: ['opportunity-filters'],
    queryFn: ({ signal }) => apiGet<OpportunityFilters>('opportunities/filters', token, signal),
    enabled: !!token,
    staleTime: 5 * 60_000,
  })
  const feed = feedQuery.data
  const results = feed?.results
  const profile = profileQuery.data

  function toggleFilter(key: keyof RecommendationFilters, value: string) {
    setPage(1)
    setFilters(current => ({ ...current, [key]: current[key].includes(value) ? current[key].filter(item => item !== value) : [...current[key], value] }))
  }

  return <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
    <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/90 backdrop-blur-xl"><div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between px-5 sm:px-8"><Link to="/app" className="flex items-center gap-2.5 font-display text-[17px] font-extrabold tracking-[-.6px] text-slate-900"><span className="grid size-9 place-items-center rounded-xl bg-primary text-white"><Sparkles size={19} /></span>MATCH<span className="-ml-2 text-primary">POINT</span></Link><nav className="hidden items-center gap-1 sm:flex"><Link to="/app" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50">Explore</Link><Link to="/app/recommendations" className="rounded-lg bg-primary/8 px-4 py-2.5 text-xs font-semibold text-primary">For you</Link><Link to="/app/saved" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50">Saved</Link><Link to="/app/profile" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50">Profile</Link><Link to="/app/insights" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50">Insights</Link></nav><div className="flex items-center gap-3"><div className="hidden text-right sm:block"><p className="text-xs font-semibold text-slate-700">{session?.user.full_name}</p><p className="mt-0.5 text-[10px] text-slate-400">Career explorer</p></div><div className="grid size-9 place-items-center rounded-full bg-[#e9e7fb] text-xs font-bold text-primary">{session?.user.full_name.charAt(0).toUpperCase()}</div><button onClick={async () => { await signOut(); navigate('/auth', { replace: true }) }} className="text-[11px] font-semibold text-slate-400 hover:text-slate-700">Sign out</button></div></div></header>

    <main className="mx-auto max-w-[1440px] px-5 pb-16 pt-8 sm:px-8 sm:pt-10">
      <section className="relative mb-7 overflow-hidden rounded-[26px] bg-[#22213e] px-6 py-7 text-white sm:px-9 sm:py-9"><div className="pointer-events-none absolute -right-12 -top-36 size-[370px] rounded-full bg-[#7164d2]/40 blur-3xl" /><div className="pointer-events-none absolute bottom-[-160px] right-[34%] size-[270px] rounded-full bg-[#73c5a0]/15 blur-3xl" /><div className="relative z-10 flex flex-col justify-between gap-6 lg:flex-row lg:items-end"><div><span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[9px] font-bold tracking-[1px] text-[#c8c2ff]"><Sparkles size={12} />YOUR CAREER, MATCHED</span><h1 className="mt-4 max-w-xl font-display text-[32px] font-extrabold leading-[1.12] tracking-[-1.2px] sm:text-[40px]">A shortlist that <span className="text-[#bdb5ff]">gets you.</span></h1><p className="mt-3 max-w-lg text-xs leading-6 text-white/60">Recommendations shaped around your skills, interests, experience, and how you want to work.</p></div><div className="flex flex-wrap gap-2"><div className="flex items-center gap-2.5 rounded-2xl border border-white/10 bg-white/[.06] px-3.5 py-3"><span className="grid size-8 place-items-center rounded-xl bg-white/10 text-[#c8c2ff]"><UserRound size={15} /></span><span><strong className="block text-sm font-bold">{profile?.skills.length ?? '—'}</strong><small className="text-[9px] text-white/50">skills in profile</small></span></div><div className="flex items-center gap-2.5 rounded-2xl border border-white/10 bg-white/[.06] px-3.5 py-3"><span className="grid size-8 place-items-center rounded-xl bg-white/10 text-emerald-200"><Target size={15} /></span><span><strong className="block text-sm font-bold">{results?.total.toLocaleString() ?? '—'}</strong><small className="text-[9px] text-white/50">opportunities scanned</small></span></div></div></div></section>

      {feed?.is_personalized ? <div className="mb-6 flex flex-col justify-between gap-4 rounded-2xl border border-emerald-100 bg-emerald-50/75 px-4 py-3.5 sm:flex-row sm:items-center"><div className="flex items-center gap-3"><span className="grid size-9 place-items-center rounded-xl bg-white text-emerald-600"><Check size={17} /></span><span><strong className="block text-xs font-bold text-emerald-900">Personalized for {profile?.full_name || session?.user.full_name}</strong><small className="mt-0.5 block text-[10px] text-emerald-800/70">Sorted by profile fit, then by listing recency.</small></span></div><span className="inline-flex items-center gap-1.5 text-[9px] font-semibold text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-400" />MATCHING IS ON</span></div> : feed?.fallback_reason && <div className="mb-6 flex flex-col justify-between gap-4 rounded-2xl border border-amber-100 bg-amber-50/80 px-4 py-3.5 sm:flex-row sm:items-center"><div className="flex items-center gap-3"><span className="grid size-9 place-items-center rounded-xl bg-white text-amber-600"><CircleHelp size={17} /></span><span><strong className="block text-xs font-bold text-amber-900">Complete your profile for personalized matches</strong><small className="mt-0.5 block text-[10px] leading-4 text-amber-800/75">{feed.fallback_reason}</small></span></div><Link to="/app" className="inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-amber-200 bg-white px-3 text-[10px] font-semibold text-amber-800 hover:bg-amber-50">Browse opportunities <ArrowUpRight size={12} /></Link></div>}

      <div className="mb-5 flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><div className="flex items-center gap-2"><h2 className="text-sm font-bold text-slate-800">Recommended for you</h2>{feed?.is_personalized && <span className="rounded-full bg-primary/8 px-2 py-1 text-[8px] font-bold uppercase tracking-[.65px] text-primary">Just for you</span>}</div><p className="mt-1 text-[10px] text-slate-400">{results ? `${results.total.toLocaleString()} opportunities ranked for your profile` : 'Finding your best matches…'}</p></div><button onClick={() => { void feedQuery.refetch(); void profileQuery.refetch() }} disabled={feedQuery.isFetching} className="inline-flex items-center gap-1.5 self-start text-[10px] font-semibold text-slate-500 hover:text-primary disabled:opacity-50 sm:self-auto"><RefreshCw size={12} className={feedQuery.isFetching ? 'animate-spin' : ''} />Refresh matches</button></div>

      <div className="mb-5 flex flex-wrap items-center gap-2"><span className="mr-1 text-[9px] font-bold tracking-[.7px] text-slate-400">TUNE YOUR FEED</span><FilterGroup label="Type" options={filtersQuery.data?.opportunity_types ?? []} selected={filters.opportunity_type} onToggle={value => toggleFilter('opportunity_type', value)} /><FilterGroup label="Work mode" options={filtersQuery.data?.work_modes ?? []} selected={filters.work_mode} onToggle={value => toggleFilter('work_mode', value)} /><button onClick={() => { setIncludeUnknown(!includeUnknown); setPage(1) }} className={`rounded-full border px-3 py-2 text-[10px] font-medium transition ${includeUnknown ? 'border-primary/20 bg-primary/8 text-primary' : 'border-slate-200 bg-white text-slate-500 hover:border-slate-300'}`}>Include status unknown</button>{(filters.opportunity_type.length + filters.work_mode.length > 0 || includeUnknown) && <button onClick={() => { setFilters(emptyFilters); setIncludeUnknown(false); setPage(1) }} className="inline-flex items-center gap-1 text-[10px] font-semibold text-primary hover:text-primary/70"><X size={12} />Reset</button>}</div>

      {feedQuery.isError && <div className="mb-5 flex flex-col items-start justify-between gap-3 rounded-2xl border border-red-100 bg-red-50 p-4 sm:flex-row sm:items-center"><div><p className="text-xs font-bold text-red-800">Recommendations couldn’t load</p><p className="mt-1 text-[11px] text-red-700/80">{feedQuery.error.message}</p></div><Button size="sm" variant="outline" onClick={() => void feedQuery.refetch()}>Try again</Button></div>}
      {feedQuery.isLoading && <RecommendationSkeleton />}
      {!feedQuery.isLoading && !feedQuery.isError && results?.items.length === 0 && <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center"><div className="mx-auto grid size-12 place-items-center rounded-2xl bg-secondary text-primary"><Compass size={21} /></div><h3 className="mt-4 text-sm font-bold text-slate-800">No matches to show yet</h3><p className="mx-auto mt-1 max-w-sm text-xs leading-5 text-slate-500">There are no active opportunities in the warehouse right now. Check back after new listings are collected.</p><Link to="/app" className="mt-5 inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-[10px] font-semibold text-slate-600 hover:border-primary/25 hover:text-primary">Explore all opportunities <ArrowRight size={13} /></Link></div>}

      <div className="space-y-3.5">{results?.items.map((item, index) => <RecommendationCard key={item.opportunity.opportunity_id} item={item} rank={(page - 1) * (results.page_size || 12) + index + 1} onOpen={() => navigate(`/app/opportunities/${item.opportunity.opportunity_id}`)} />)}</div>
      {results && results.total > 0 && <div className="mt-6 flex flex-col items-center justify-between gap-3 rounded-2xl border border-white bg-white px-4 py-3.5 shadow-sm sm:flex-row"><p className="text-[11px] text-slate-400">Showing <strong className="text-slate-700">{(page - 1) * results.page_size + 1}–{Math.min(page * results.page_size, results.total)}</strong> of <strong className="text-slate-700">{results.total.toLocaleString()}</strong></p><div className="flex items-center gap-2"><Button size="sm" variant="outline" disabled={page <= 1 || feedQuery.isFetching} onClick={() => setPage(current => Math.max(1, current - 1))}><ChevronLeft size={14} />Previous</Button><span className="px-2 text-[11px] text-slate-500">Page {page}</span><Button size="sm" variant="outline" disabled={!results.has_next_page || feedQuery.isFetching} onClick={() => setPage(current => current + 1)}>Next<ChevronRight size={14} /></Button></div></div>}
    </main>
  </div>
}

function RecommendationCard({ item, rank, onOpen }: { item: RecommendedOpportunity; rank: number; onOpen: () => void }) {
  const { opportunity, match } = item
  const percent = match.overall_score == null ? null : Math.round(match.overall_score * 100)
  return <article className="rounded-2xl border border-white bg-white p-4 shadow-[0_14px_35px_-30px_rgba(30,41,80,.38)] sm:p-5"><div className="flex flex-col gap-4 lg:flex-row lg:items-start"><div className="flex min-w-0 flex-1 items-start gap-3.5"><div className="grid size-11 shrink-0 place-items-center rounded-[14px] bg-[#eee9fb] text-sm font-extrabold text-[#7965ba]">{(opportunity.organization || opportunity.primary_source_name || 'M').charAt(0).toUpperCase()}</div><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="rounded-full bg-slate-100 px-2 py-1 text-[8px] font-bold text-slate-500">#{rank} MATCH</span>{opportunity.opportunity_type && <span className="text-[9px] font-medium text-primary">{humanize(opportunity.opportunity_type)}</span>}</div><button onClick={onOpen} className="mt-1.5 block text-left font-display text-[15px] font-bold leading-5 text-slate-800 hover:text-primary">{opportunity.title}</button><p className="mt-1 text-[11px] text-slate-500">{opportunity.organization || opportunity.primary_source_name}</p><div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1.5 text-[9px] text-slate-400"><span className="inline-flex items-center gap-1"><MapPin size={11} />{opportunity.location?.display || 'Location not specified'}</span><span className="inline-flex items-center gap-1"><BriefcaseBusiness size={11} />{[...(opportunity.work_modes ?? []).map(humanize), ...(opportunity.employment_types ?? []).map(humanize)].join(' · ') || 'Details not specified'}</span></div></div></div><div className="flex items-center gap-4 lg:w-[360px] lg:justify-end"><ScoreBadge percent={percent} evaluable={match.is_evaluable} /><div className="grid flex-1 grid-cols-2 gap-x-3 gap-y-2 sm:grid-cols-5 lg:max-w-[290px]">{factorNames.map(([key, label]) => <FactorMini key={key} label={label} factor={match.factors[key]} />)}</div></div></div>
    <div className="mt-4 grid gap-3 border-t border-slate-100 pt-3.5 lg:grid-cols-[1fr_auto] lg:items-end"><div><p className="mb-2 text-[8px] font-bold tracking-[.7px] text-slate-400">WHY IT MATCHES</p>{match.recommendation_reasons.length > 0 ? <ul className="flex flex-wrap gap-x-5 gap-y-1.5">{match.recommendation_reasons.slice(0, 3).map(reason => <li key={reason} className="inline-flex max-w-full items-start gap-1.5 text-[10px] leading-4 text-slate-600"><Check size={12} className="mt-0.5 shrink-0 text-emerald-500" />{reason}</li>)}</ul> : <p className="text-[10px] text-slate-400">Add profile details to see why opportunities match.</p>}{match.matching_skills.length > 0 && <div className="mt-2.5 flex flex-wrap gap-1.5">{match.matching_skills.slice(0, 5).map(skill => <span key={skill} className="rounded-full bg-emerald-50 px-2 py-1 text-[8px] font-semibold text-emerald-700">{skill}</span>)}{match.missing_skills.slice(0, 3).map(skill => <span key={skill} className="rounded-full bg-amber-50 px-2 py-1 text-[8px] font-medium text-amber-700">Learn: {skill}</span>)}</div>}{match.unknown_information.length > 0 && <p className="mt-2 flex items-start gap-1.5 text-[9px] leading-4 text-slate-400"><CircleHelp size={11} className="mt-0.5 shrink-0" />{match.unknown_information.slice(0, 2).join(' ')}</p>}</div><button onClick={onOpen} className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-primary/15 bg-primary/[.04] px-3.5 text-[10px] font-semibold text-primary transition hover:bg-primary hover:text-white">See opportunity <ArrowUpRight size={13} /></button></div>
  </article>
}

function ScoreBadge({ percent, evaluable }: { percent: number | null; evaluable: boolean }) {
  if (percent === null || !evaluable) return <div className="flex h-[64px] w-[76px] shrink-0 flex-col items-center justify-center rounded-2xl bg-slate-50"><span className="text-sm font-bold text-slate-400">—</span><span className="mt-0.5 text-[8px] font-semibold text-slate-400">building fit</span></div>
  return <div className="relative grid size-[68px] shrink-0 place-items-center rounded-full" style={{ background: `conic-gradient(#6f63cf ${percent}%, #eeedf6 ${percent}% 100%)` }}><div className="grid size-[58px] place-items-center rounded-full bg-white"><span className="text-[15px] font-extrabold tracking-[-.5px] text-slate-800">{percent}<small className="text-[9px]">%</small></span><span className="-mt-2 text-[7px] font-bold uppercase tracking-[.6px] text-primary">match</span></div></div>
}

function FactorMini({ label, factor }: { label: string; factor: RecommendedOpportunity['match']['factors']['skills'] }) {
  const percent = factor.score == null ? 0 : Math.round(factor.score * 100)
  return <div title={factor.reason ?? label}><div className="flex items-center justify-between gap-1 text-[8px]"><span className="truncate text-slate-400">{label}</span><span className="font-semibold text-slate-600">{factor.is_evaluated ? `${percent}%` : '—'}</span></div><div className="mt-1 h-1 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${factor.is_evaluated ? 'bg-primary/70' : 'bg-transparent'}`} style={{ width: `${percent}%` }} /></div></div>
}

function FilterGroup({ label, options, selected, onToggle }: { label: string; options: { value: string; count: number }[]; selected: string[]; onToggle: (value: string) => void }) {
  if (options.length === 0) return null
  return <div className="flex flex-wrap items-center gap-1.5"><span className="mr-0.5 text-[9px] text-slate-400">{label}</span>{options.slice(0, 5).map(option => <button key={option.value} onClick={() => onToggle(option.value)} className={`rounded-full border px-2.5 py-1.5 text-[9px] font-medium transition ${selected.includes(option.value) ? 'border-primary/25 bg-primary/8 text-primary' : 'border-slate-200 bg-white text-slate-500 hover:border-primary/20 hover:text-primary'}`}>{humanize(option.value)} <span className="opacity-60">{option.count}</span></button>)}</div>
}

function RecommendationSkeleton() { return <div className="space-y-3">{Array.from({ length: 4 }, (_, index) => <div key={index} className="h-[175px] animate-pulse rounded-2xl border border-white bg-white p-5"><div className="flex gap-4"><div className="size-11 rounded-xl bg-slate-100" /><div className="flex-1 space-y-2"><div className="h-3 w-1/3 rounded bg-slate-100" /><div className="h-3 w-1/2 rounded bg-slate-50" /><div className="mt-3 h-2 w-2/3 rounded bg-slate-50" /></div><div className="size-16 rounded-full bg-slate-100" /></div><div className="mt-6 h-8 w-2/3 rounded bg-slate-50" /></div>)}</div> }
function humanize(value: string) { return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, character => character.toUpperCase()) }

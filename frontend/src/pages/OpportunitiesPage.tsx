import { AppHeader } from "../components/AppHeader"
import { useDeferredValue, useMemo, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, ArrowUpRight, BriefcaseBusiness, Building2, Check, ChevronDown, Clock3, ExternalLink, Filter, MapPin, Search, SlidersHorizontal, Target, X } from 'lucide-react'
import { useAuth } from '../auth'
import { apiGet, apiWrite, type Opportunity, type OpportunityDetail, type OpportunityFilters, type OpportunityFit, type OpportunitySkillGap, type PagedResult, type SavedOpportunity } from '../api'
import { formatDeadlineDisplay, formatEligibilityDisplay, formatOpportunityDate, formatSalaryWithPeriod } from '../lib/opportunityContract'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'

type Filters = { opportunity_type: string[]; work_mode: string[]; employment_type: string[]; experience_level: string[] }
const initialFilters: Filters = { opportunity_type: [], work_mode: [], employment_type: [], experience_level: [] }

export function OpportunitiesPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { session } = useAuth()
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState<Filters>(initialFilters)
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('default')
  const deferredSearch = useDeferredValue(search)
  const token = session?.access_token ?? ''

  const queryString = useMemo(() => {
    const params = new URLSearchParams({ page: String(page), page_size: '12', sort })
    if (deferredSearch.trim()) params.set('q', deferredSearch.trim())
    if (statusFilter !== 'default') params.append('status', statusFilter)
    for (const [key, values] of Object.entries(filters)) for (const value of values) params.append(key, value)
    return params.toString()
  }, [page, sort, deferredSearch, statusFilter, filters])

  const opportunitiesQuery = useQuery({
    queryKey: ['opportunities', queryString],
    queryFn: ({ signal }) => apiGet<PagedResult<Opportunity>>(`opportunities?${queryString}`, token, signal),
    enabled: !!token,
    placeholderData: previous => previous,
  })
  const filtersQuery = useQuery({
    queryKey: ['opportunity-filters'],
    queryFn: ({ signal }) => apiGet<OpportunityFilters>('opportunities/filters', token, signal),
    enabled: !!token,
    staleTime: 5 * 60 * 1000,
  })
  const detailQuery = useQuery({
    queryKey: ['opportunity', id],
    queryFn: ({ signal }) => apiGet<OpportunityDetail>(`opportunities/${id}`, token, signal),
    enabled: !!token && !!id,
  })
  const result = opportunitiesQuery.data
  const filterData = filtersQuery.data
  const toggleFilter = (key: keyof Filters, value: string) => {
    setPage(1)
    setFilters(current => ({ ...current, [key]: current[key].includes(value) ? current[key].filter(item => item !== value) : [...current[key], value] }))
  }
  const resetFilters = () => { setFilters(initialFilters); setSearch(''); setPage(1); setStatusFilter('default') }

  return <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
    <AppHeader />

    <main className="mx-auto max-w-[1440px] px-5 pb-16 pt-8 sm:px-8 sm:pt-10">
      <div className="mb-8 flex flex-col justify-between gap-5 lg:flex-row lg:items-end"><div><div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary"><span className="size-1.5 rounded-full bg-emerald-400" />YOUR NEXT MOVE STARTS HERE</div><h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">Find your <span className="text-primary">match.</span></h1><p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">Explore opportunities that move your career forward. Search across sources, all in one place.</p></div><div className="flex items-center gap-2 rounded-2xl border border-white bg-white px-4 py-3 shadow-sm"><div className="grid size-9 place-items-center rounded-xl bg-emerald-50 text-emerald-600"><BriefcaseBusiness size={17} /></div><div><strong className="block text-sm font-bold text-slate-800">{result?.total.toLocaleString() ?? '—'}</strong><span className="text-[10px] text-slate-400">open opportunities</span></div></div></div>

      <form onSubmit={event => { event.preventDefault(); setPage(1) }} className="mb-5 flex flex-col gap-2 rounded-2xl border border-white bg-white p-2 shadow-[0_12px_32px_-24px_rgba(29,39,73,.35)] sm:flex-row"><div className="relative flex-1"><Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={18} /><Input value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} placeholder="Try ‘Product Designer’, ‘marketing’, or a company…" className="h-12 border-0 bg-transparent pl-11 shadow-none focus:ring-0" /></div><div className="flex gap-2"><label className="flex h-12 items-center gap-2 rounded-xl border border-slate-100 px-3 text-xs text-slate-600"><SlidersHorizontal size={14} className="text-slate-400" /><select value={sort} onChange={event => setSort(event.target.value)} className="max-w-[135px] cursor-pointer bg-transparent font-medium outline-none"><option value="newest">Most recent</option><option value="relevance" disabled={!search.trim()}>Relevance</option><option value="recently_collected">Recently collected</option></select><ChevronDown size={13} /></label><Button type="submit" className="h-12 px-5"><Search size={16} /><span className="hidden sm:inline">Search</span></Button></div></form>

      <div className="mb-6 flex flex-wrap items-center gap-2"><span className="mr-1 inline-flex items-center gap-1.5 text-[10px] font-bold tracking-[.7px] text-slate-400"><Filter size={13} />QUICK FILTERS</span><select
  aria-label="Opportunity status"
  value={statusFilter}
  onChange={event => {
    setStatusFilter(event.target.value)
    setPage(1)
  }}
  className="h-[34px] cursor-pointer rounded-full border border-slate-200 bg-white px-3.5 text-[11px] font-medium text-slate-600 outline-none hover:border-primary/30"
>
  <option value="default">Active &amp; Unknown</option>
  <option value="active">Active only</option>
  <option value="unknown">Unknown only</option>
  <option value="expired">Expired</option>
  <option value="closed">Closed</option>
  <option value="all">All statuses</option>
</select>{(['opportunity_type', 'work_mode', 'employment_type', 'experience_level'] as const).map(key => <select key={key} value={filters[key][0] ?? ''} onChange={event => { if (event.target.value) toggleFilter(key, event.target.value); else { setFilters(current => ({ ...current, [key]: [] })); setPage(1) } }} className="h-[34px] cursor-pointer rounded-full border border-slate-200 bg-white px-3.5 text-[11px] font-medium text-slate-500 outline-none hover:border-primary/30"><option value="">{filterLabel(key)}</option>{(filterData?.[filterMetaKey(key)] ?? []).map(option => <option key={option.value} value={option.value}>{humanize(option.value)} ({option.count})</option>)}</select>)}{(Object.values(filters).some(values => values.length) || search || statusFilter !== 'default') && <button onClick={resetFilters} className="inline-flex items-center gap-1 text-[10px] font-semibold text-primary hover:text-primary/70"><X size={12} />Clear all</button>}</div>

      <div className="mb-4 flex items-center justify-between"><div><h2 className="text-sm font-bold text-slate-800">Opportunities for you</h2><p className="mt-1 text-[10px] text-slate-400">{result ? `${result.total.toLocaleString()} results${search ? ` for “${search}”` : ''}` : 'Loading opportunity listings…'}</p></div><span className="hidden items-center gap-1.5 text-[10px] text-slate-400 sm:flex"><span className="size-1.5 rounded-full bg-emerald-400" />Fresh listings from multiple sources</span></div>

      {opportunitiesQuery.isError && <ErrorPanel message={opportunitiesQuery.error.message} onRetry={() => opportunitiesQuery.refetch()} />}
      {opportunitiesQuery.isLoading && <CardSkeleton />}
      {!opportunitiesQuery.isLoading && !opportunitiesQuery.isError && result?.items.length === 0 && <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center"><div className="mx-auto grid size-12 place-items-center rounded-2xl bg-secondary text-primary"><Search size={20} /></div><h3 className="mt-4 text-sm font-bold text-slate-800">No opportunities found</h3><p className="mx-auto mt-1 max-w-sm text-xs leading-5 text-slate-500">Try changing your search or clearing some filters to see more opportunities.</p><Button variant="outline" size="sm" className="mt-5" onClick={resetFilters}>Clear filters</Button></div>}
      <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">{result?.items.map(item => <OpportunityCard key={item.opportunity_id} item={item} onClick={() => navigate(`/app/opportunities/${item.opportunity_id}`)} />)}</div>

      {result && result.total > 0 && <div className="mt-7 flex flex-col items-center justify-between gap-3 rounded-2xl border border-white bg-white px-4 py-3.5 shadow-sm sm:flex-row"><p className="text-[11px] text-slate-400">Showing <strong className="text-slate-700">{(page - 1) * result.page_size + 1}–{Math.min(page * result.page_size, result.total)}</strong> of <strong className="text-slate-700">{result.total.toLocaleString()}</strong> opportunities</p><div className="flex items-center gap-2"><Button variant="outline" size="sm" disabled={page <= 1 || opportunitiesQuery.isFetching} onClick={() => setPage(current => Math.max(1, current - 1))}><ArrowLeft size={14} />Previous</Button><span className="px-2 text-[11px] text-slate-500">Page {page}</span><Button variant="outline" size="sm" disabled={!result.has_next_page || opportunitiesQuery.isFetching} onClick={() => setPage(current => current + 1)}>Next<ArrowRight size={14} /></Button></div></div>}
    </main>

    {id && <OpportunityDialog detail={detailQuery.data} loading={detailQuery.isLoading} error={detailQuery.error instanceof Error ? detailQuery.error.message : ''} onClose={() => navigate('/app/explore')} />}
  </div>
}

function OpportunityCard({ item, onClick }: { item: Opportunity; onClick: () => void }) {
  const companyInitial = (item.organization?.trim() || item.primary_source_name || 'M').charAt(0).toUpperCase()
  const palette = ['bg-[#e6f4ed] text-[#2d9674]', 'bg-[#eee9fb] text-[#7965ba]', 'bg-[#fff0e7] text-[#ce8458]', 'bg-[#e6eefb] text-[#5c79bb]']
  const paletteIndex = companyInitial.charCodeAt(0) % palette.length
  return <article onClick={onClick} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') onClick() }} tabIndex={0} role="button" className="group cursor-pointer rounded-2xl border border-white bg-white p-4 shadow-[0_14px_35px_-30px_rgba(30,41,80,.38)] transition duration-200 hover:-translate-y-0.5 hover:border-primary/15 hover:shadow-[0_18px_42px_-28px_rgba(56,48,130,.24)] focus:outline-none focus:ring-4 focus:ring-primary/10"><div className="flex items-start gap-3"><div className={`grid size-11 shrink-0 place-items-center rounded-[14px] text-sm font-extrabold ${palette[paletteIndex]}`}>{companyInitial}</div><div className="min-w-0 flex-1"><h3 className="line-clamp-2 text-[13px] font-bold leading-5 text-slate-800 group-hover:text-primary">{item.title}</h3>{item.lifecycle?.effective_status === "unknown" && <span className="mt-1 inline-block rounded-full bg-amber-50 px-2 py-1 text-[9px] font-medium text-amber-700">Availability not confirmed</span>}<p className="mt-0.5 truncate text-[11px] text-slate-500">{item.organization || item.primary_source_name}</p></div><ArrowUpRight size={16} className="mt-1 shrink-0 text-slate-300 transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary" /></div><div className="mt-4 flex flex-wrap gap-x-3 gap-y-2 text-[10px] text-slate-400"><span className="inline-flex items-center gap-1"><MapPin size={12} />{item.location?.display || 'Location not specified'}</span><span className="inline-flex items-center gap-1"><BriefcaseBusiness size={12} />{humanize(item.opportunity_type)}</span>{item.dates?.published_at && <span className="inline-flex items-center gap-1"><Clock3 size={12} />{formatOpportunityDate(item.dates.published_at)}</span>}</div><div className="mt-4 flex min-h-7 flex-wrap items-center gap-1.5">{item.work_modes?.slice(0, 2).map(mode => <Tag key={mode}>{humanize(mode)}</Tag>)}{item.experience?.level && <Tag>{humanize(item.experience.level)}</Tag>}{item.salary?.has_disclosed_salary && <Tag tone="green">{formatSalaryWithPeriod(item.salary.min, item.salary.max, item.salary.currency, item.salary.period)}</Tag>}{item.dates?.deadline && item.dates.is_deadline_reliable && <Tag>Deadline: {formatOpportunityDate(item.dates.deadline)}</Tag>}</div><div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3"><span className="inline-flex items-center gap-1.5 text-[9px] font-medium text-slate-400"><Building2 size={12} />{item.source_count > 1 ? `${item.source_count} sources` : item.primary_source_name}</span><SaveButton opportunityId={item.opportunity_id} /><span className="text-[9px] font-semibold text-primary">View details <ArrowRight size={11} className="ml-0.5 inline" /></span></div></article>
}

function SaveButton({ opportunityId }: { opportunityId: string }) {
  const { session } = useAuth()
  const queryClient = useQueryClient()
  const token = session?.access_token ?? ''
  const queryKey = ['saved-status', opportunityId]
  const status = useQuery({ queryKey, queryFn: ({ signal }) => apiGet<SavedOpportunity>(`users/me/saved/${opportunityId}`, token, signal), enabled: !!token, retry: false })
  const mutation = useMutation({
    mutationFn: () => status.data
      ? apiWrite(`users/me/saved/${opportunityId}`, token, 'DELETE')
      : apiWrite(`users/me/saved/${opportunityId}`, token, 'PUT', {}),
    onSuccess: async () => { await Promise.all([queryClient.invalidateQueries({ queryKey }), queryClient.invalidateQueries({ queryKey: ['saved-opportunities'] })]) },
  })
  return <button aria-label={status.data ? 'Remove from saved opportunities' : 'Save opportunity'} title={mutation.error?.message} disabled={mutation.isPending} onClick={event => { event.stopPropagation(); mutation.mutate() }} className={`rounded-lg px-2.5 py-1.5 text-[9px] font-semibold transition ${status.data ? 'bg-primary/10 text-primary' : 'bg-slate-50 text-slate-500 hover:bg-primary/10 hover:text-primary'} disabled:opacity-50`}>{mutation.isPending ? 'Saving…' : status.data ? 'Saved' : 'Save'}</button>
}

function OpportunityDialog({ detail, loading, error, onClose }: { detail?: OpportunityDetail; loading: boolean; error: string; onClose: () => void }) {
  return <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-5" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}><section role="dialog" aria-modal="true" aria-label="Opportunity details" className="max-h-[92vh] w-full max-w-[700px] overflow-auto rounded-t-[26px] bg-[#fbfbfe] shadow-2xl sm:rounded-[26px]"><div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur sm:px-7"><Link to="/app/explore" className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-primary"><ArrowLeft size={14} />Back to opportunities</Link><button onClick={onClose} aria-label="Close details" className="grid size-8 place-items-center rounded-full bg-slate-100 text-slate-500 hover:bg-slate-200"><X size={16} /></button></div>{loading ? <div className="space-y-4 p-7"><div className="h-5 w-2/3 animate-pulse rounded bg-slate-200" /><div className="h-4 w-1/2 animate-pulse rounded bg-slate-100" /><div className="h-40 animate-pulse rounded-2xl bg-slate-100" /></div> : error ? <div className="p-8 text-center"><h2 className="text-sm font-bold text-slate-800">Couldn’t load this opportunity</h2><p className="mt-2 text-xs text-slate-500">{error}</p></div> : detail ? <DetailContent detail={detail} /> : null}</section></div>
}

function DetailContent({ detail }: { detail: OpportunityDetail }) {
  const sources = detail.sources?.all_source_urls ?? []
  const deadlineInfo = formatDeadlineDisplay(detail.dates)
  return <div className="p-5 sm:p-7"><div className="flex items-start gap-4"><div className="grid size-14 shrink-0 place-items-center rounded-2xl bg-primary/10 font-display text-xl font-extrabold text-primary">{(detail.organization || detail.primary_source_name || 'M').charAt(0).toUpperCase()}</div><div className="min-w-0 flex-1"><p className="text-[10px] font-semibold uppercase tracking-[.8px] text-primary">{detail.organization || detail.primary_source_name}</p><h2 className="mt-1 font-display text-2xl font-extrabold leading-tight tracking-[-.8px] text-slate-900">{detail.title}</h2>{detail.lifecycle?.effective_status === "unknown" && <p className="mt-2 text-xs font-medium text-amber-700">Availability not confirmed. Check the original source before applying.</p>}<p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500"><span className="inline-flex items-center gap-1"><MapPin size={13} />{detail.location?.display || 'Location not specified'}</span><span className="inline-flex items-center gap-1"><BriefcaseBusiness size={13} />{humanize(detail.opportunity_type)}</span></p></div></div><div className="mt-5 flex flex-wrap gap-2">{detail.work_modes?.map(mode => <Tag key={mode}>{humanize(mode)}</Tag>)}{detail.employment_types?.map(type => <Tag key={type}>{humanize(type)}</Tag>)}{detail.experience?.level && <Tag>{humanize(detail.experience.level)}</Tag>}</div><div className="mt-6 grid gap-3 sm:grid-cols-2"><Info label="Salary" value={detail.salary?.has_disclosed_salary ? formatSalaryWithPeriod(detail.salary.min, detail.salary.max, detail.salary.currency, detail.salary.period) : 'Not disclosed'} /><Info label="Published" value={detail.dates?.published_at ? formatOpportunityDate(detail.dates.published_at) : 'Date not provided'} note={detail.dates?.published_at_precision ? `Precision: ${detail.dates.published_at_precision}` : undefined} /><Info label="Application deadline" value={deadlineInfo.primary} note={deadlineInfo.meta ?? undefined} warning={deadlineInfo.unreliableWarning ?? undefined} /><Info label="Eligibility" value={formatEligibilityDisplay(detail.applicant_eligibility_raw)} /></div><OpportunityFitPanel opportunityId={detail.opportunity_id} /><section className="mt-7"><h3 className="text-sm font-bold text-slate-800">About the opportunity</h3>{detail.description ? <p className="mt-2 whitespace-pre-line text-xs leading-6 text-slate-600">{detail.description}</p> : <p className="mt-2 text-xs text-slate-400">No description was provided by the source.</p>}</section>{detail.requirements && <section className="mt-6"><h3 className="text-sm font-bold text-slate-800">Requirements</h3><p className="mt-2 whitespace-pre-line text-xs leading-6 text-slate-600">{detail.requirements}</p></section>}{detail.required_skills && detail.required_skills.length > 0 && <section className="mt-6"><h3 className="text-sm font-bold text-slate-800">Skills</h3><div className="mt-2 flex flex-wrap gap-2">{detail.required_skills.map(skill => <Tag key={skill}>{skill}</Tag>)}</div></section>}<section className="mt-7 rounded-2xl border border-slate-100 bg-white p-4"><div className="flex items-center justify-between"><div><h3 className="text-xs font-bold text-slate-800">Apply at the source</h3><p className="mt-1 text-[10px] text-slate-400">{sources.length || detail.source_count} source listing{(sources.length || detail.source_count) === 1 ? '' : 's'} for this opportunity</p></div><a href={detail.sources?.primary_source_url || detail.primary_source_url} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-[10px] font-semibold text-white hover:bg-primary/90">View opportunity <ExternalLink size={12} /></a></div>{sources.length > 1 && <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">{sources.map(source => <a key={source.source_url} href={source.source_url} target="_blank" rel="noreferrer" className="flex items-center justify-between rounded-lg px-2 py-2 text-[10px] text-slate-500 hover:bg-slate-50 hover:text-primary"><span>{source.source_name}{source.is_primary_source && <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-[8px] font-semibold text-emerald-600">Primary</span>}</span><ExternalLink size={12} /></a>)}</div>}</section></div>
}

function OpportunityFitPanel({ opportunityId }: { opportunityId: string }) {
  const { session } = useAuth()
  const token = session?.access_token ?? ''
  const match = useQuery({ queryKey: ['opportunity-match', opportunityId], queryFn: ({ signal }) => apiGet<OpportunityFit>(`opportunities/${opportunityId}/match`, token, signal), enabled: !!token })
  const gap = useQuery({ queryKey: ['opportunity-skill-gap', opportunityId], queryFn: ({ signal }) => apiGet<OpportunitySkillGap>(`opportunities/${opportunityId}/skill-gap`, token, signal), enabled: !!token })
  const factors = match.data?.factors ? Object.entries(match.data.factors) : []
  return <section className="mt-6 rounded-2xl border border-primary/10 bg-primary/[.025] p-4 sm:p-5"><div className="flex items-center gap-2"><span className="grid size-8 place-items-center rounded-xl bg-white text-primary"><Target size={15} /></span><div><h3 className="text-xs font-bold text-slate-800">Your fit for this opportunity</h3><p className="mt-0.5 text-[9px] text-slate-400">Based on your profile and the information available in this listing.</p></div></div>
    {(match.isLoading || gap.isLoading) && <div className="mt-4 h-20 animate-pulse rounded-xl bg-white/80" />}
    {match.isError && gap.isError && <p className="mt-3 text-[10px] text-slate-500">{match.error.message}</p>}
    {match.data && <div className="mt-4"><div className="flex items-center gap-4"><div className="grid size-[58px] shrink-0 place-items-center rounded-full border-[5px] border-primary/15 bg-white"><strong className="font-display text-sm text-slate-800">{match.data.overall_score != null && match.data.is_evaluable ? `${Math.round(match.data.overall_score * 100)}%` : '—'}</strong></div><div><strong className="block text-[11px] text-slate-700">{match.data.is_evaluable ? 'Profile match' : 'Add profile details for a match score'}</strong><span className="text-[9px] text-slate-400">{match.data.recommendation_reasons[0] || 'MATCHPOINT compares your skills, interests, experience, location, and work mode.'}</span></div></div><div className="mt-4 grid gap-2 sm:grid-cols-5">{factors.map(([key, factor]) => <div key={key} className="rounded-lg bg-white/80 px-2.5 py-2"><div className="flex justify-between gap-1 text-[8px]"><span className="truncate text-slate-400">{humanize(key)}</span><strong className="text-slate-600">{factor.is_evaluated && factor.score != null ? `${Math.round(factor.score * 100)}%` : '—'}</strong></div><div className="mt-1.5 h-1 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-primary/70" style={{ width: `${factor.is_evaluated && factor.score != null ? factor.score * 100 : 0}%` }} /></div></div>)}</div></div>}
    {gap.data && <div className="mt-4 border-t border-primary/10 pt-3"><div className="flex flex-wrap items-center justify-between gap-2"><strong className="text-[10px] text-slate-700">Required skill coverage</strong><span className="text-[9px] text-slate-500">{gap.data.has_required_skills_data ? `${gap.data.matching_count} of ${gap.data.total_required_skills} skills match` : 'No skills were listed by the source'}</span></div>{gap.data.coverage_ratio != null && <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white"><div className="h-full rounded-full bg-emerald-500" style={{ width: `${Math.max(0, Math.min(gap.data.coverage_ratio * 100, 100))}%` }} /></div>}<div className="mt-2 flex flex-wrap gap-1.5">{gap.data.matching_skills.map(skill => <span key={`match-${skill}`} className="rounded-full bg-emerald-50 px-2 py-1 text-[8px] font-semibold text-emerald-700">{skill}</span>)}{gap.data.missing_skills.map(skill => <Link key={`gap-${skill}`} to={`/app/learning?q=${encodeURIComponent(skill)}`} className="rounded-full bg-amber-50 px-2 py-1 text-[8px] font-medium text-amber-700 hover:bg-amber-100">Learn: {skill}</Link>)}</div>{gap.data.note && <p className="mt-2 text-[9px] text-slate-400">{gap.data.note}</p>}</div>}
  </section>
}

function Info({ label, value, note, warning }: { label: string; value: string; note?: string; warning?: string }) { return <div className="rounded-xl border border-slate-100 bg-white p-3.5"><p className="text-[9px] font-semibold uppercase tracking-[.65px] text-slate-400">{label}</p><p className="mt-1.5 text-[11px] font-semibold text-slate-700">{value}</p>{note && <p className="mt-1 text-[10px] text-slate-400">{note}</p>}{warning && <p className="mt-1 text-[10px] font-medium text-amber-700">{warning}</p>}</div> }
function Tag({ children, tone }: { children: ReactNode; tone?: 'green' }) { return <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[9px] font-semibold ${tone === 'green' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'}`}>{tone === 'green' && <Check size={10} />}{children}</span> }
function ErrorPanel({ message, onRetry }: { message: string; onRetry: () => void }) { return <div className="mb-4 flex flex-col items-start justify-between gap-3 rounded-2xl border border-red-100 bg-red-50 p-4 sm:flex-row sm:items-center"><div><p className="text-xs font-bold text-red-800">Couldn’t load opportunities</p><p className="mt-1 text-[11px] text-red-700/80">{message}</p></div><Button size="sm" variant="outline" onClick={onRetry}>Try again</Button></div> }
function CardSkeleton() { return <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, index) => <div key={index} className="h-[185px] animate-pulse rounded-2xl border border-white bg-white p-4"><div className="flex gap-3"><div className="size-11 rounded-xl bg-slate-100" /><div className="flex-1 space-y-2"><div className="h-3 w-3/4 rounded bg-slate-100" /><div className="h-2.5 w-1/2 rounded bg-slate-50" /></div></div><div className="mt-6 h-2 w-2/3 rounded bg-slate-50" /><div className="mt-4 h-6 w-1/2 rounded-full bg-slate-50" /></div>)}</div> }
function humanize(value: string) { return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, character => character.toUpperCase()) }
function filterLabel(key: keyof Filters) { return ({ opportunity_type: 'Opportunity type', work_mode: 'Work mode', employment_type: 'Employment', experience_level: 'Experience' })[key] }
function filterMetaKey(key: keyof Filters) { return ({ opportunity_type: 'opportunity_types', work_mode: 'work_modes', employment_type: 'employment_types', experience_level: 'experience_levels' })[key] as 'opportunity_types' | 'work_modes' | 'employment_types' | 'experience_levels' }

import { useDeferredValue, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Building2,
  CalendarClock,
  ExternalLink,
  Filter,
  GraduationCap,
  MapPin,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { AppHeader } from '../components/AppHeader'
import { useAuth } from '../auth'
import {
  apiGet,
  type LearningFeed,
  type Opportunity,
  type OpportunityDetail,
  type OpportunityFilters,
} from '../api'
import { buildLearningQueryString, formatLearningDeadline, formatShortDate } from '../lib/learning'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'

interface LearningSourceItem {
  source_listing_id: string
  source_name: string
  source_display_name: string
  source_url: string
  external_application_url_raw: string | null
  is_primary_source: boolean
}

export function LearningPage() {
  const { session } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialQuery = searchParams.get('q') ?? ''

  const [search, setSearch] = useState(initialQuery)
  const [category, setCategory] = useState('')
  const [source, setSource] = useState('')
  const [workMode, setWorkMode] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  useEffect(() => {
    const paramQuery = searchParams.get('q') ?? ''
    if (paramQuery !== search) {
      setSearch(paramQuery)
      setPage(1)
    }
    // Sync when navigating from a skill chip into /app/learning?q=...
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams])

  const deferredSearch = useDeferredValue(search)
  const token = session?.access_token ?? ''

  const queryString = useMemo(
    () =>
      buildLearningQueryString({
        q: deferredSearch,
        category,
        source,
        workMode,
        page,
        pageSize: 12,
        sort,
      }),
    [deferredSearch, category, source, workMode, page, sort]
  )

  const learningQuery = useQuery({
    queryKey: ['learning', queryString],
    queryFn: ({ signal }) => apiGet<LearningFeed>(`learning?${queryString}`, token, signal),
    enabled: !!token,
    placeholderData: previous => previous,
  })

  const filtersQuery = useQuery({
    queryKey: ['opportunity-filters'],
    queryFn: ({ signal }) => apiGet<OpportunityFilters>('opportunities/filters', token, signal),
    enabled: !!token,
    staleTime: 5 * 60_000,
  })

  const detailQuery = useQuery({
    queryKey: ['learning-detail', selectedId],
    queryFn: ({ signal }) => apiGet<OpportunityDetail>(`learning/${selectedId}`, token, signal),
    enabled: !!token && !!selectedId,
  })

  const sourcesQuery = useQuery({
    queryKey: ['learning-sources', selectedId],
    queryFn: ({ signal }) => apiGet<LearningSourceItem[]>(`learning/${selectedId}/sources`, token, signal),
    enabled: !!token && !!selectedId,
  })

  const result = learningQuery.data
  const filterData = filtersQuery.data
  const hasFilters = Boolean(search.trim() || category || source || workMode)

  const resetFilters = () => {
    setSearch('')
    setCategory('')
    setSource('')
    setWorkMode('')
    setSort('newest')
    setPage(1)
    if (searchParams.has('q')) {
      setSearchParams({}, { replace: true })
    }
  }

  return (
    <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
      <AppHeader />

      <main className="mx-auto max-w-[1440px] px-5 pb-16 pt-8 sm:px-8 sm:pt-10">
        <div className="mb-8 flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
          <div>
            <div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary">
              <GraduationCap size={14} />
              TRAINING &amp; PROGRAMS
            </div>
            <h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">
              Learn and <span className="text-primary">level up.</span>
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">
              Discover courses, bootcamps, and training programs. Check the original source for current availability.
            </p>
          </div>
          <div className="flex items-center gap-2 rounded-2xl border border-white bg-white px-4 py-3 shadow-sm">
            <div className="grid size-9 place-items-center rounded-xl bg-primary/10 text-primary">
              <BookOpen size={17} />
            </div>
            <div>
              <strong className="block text-sm font-bold text-slate-800">
                {result?.total.toLocaleString() ?? '—'}
              </strong>
              <span className="text-[10px] text-slate-400">training opportunities</span>
            </div>
          </div>
        </div>

        <form
          onSubmit={event => {
            event.preventDefault()
            setPage(1)
          }}
          className="mb-5 flex flex-col gap-2 rounded-2xl border border-white bg-white p-2 shadow-[0_12px_32px_-24px_rgba(29,39,73,.35)] sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <Input
              value={search}
              onChange={event => {
                setSearch(event.target.value)
                setPage(1)
              }}
              placeholder="Search courses, bootcamps, skills, or providers…"
              className="h-12 border-0 bg-transparent pl-11 shadow-none focus:ring-0"
            />
          </div>
          <div className="flex gap-2">
            <label className="flex h-12 items-center gap-2 rounded-xl border border-slate-100 px-3 text-xs text-slate-600">
              <SlidersHorizontal size={14} className="text-slate-400" />
              <select
                value={sort}
                onChange={event => setSort(event.target.value)}
                className="max-w-[140px] cursor-pointer bg-transparent font-medium outline-none"
              >
                <option value="newest">Most recent</option>
                <option value="relevance" disabled={!search.trim()}>
                  Relevance
                </option>
                <option value="recently_collected">Recently collected</option>
              </select>
            </label>
            <Button type="submit" className="h-12 px-5">
              <Search size={16} />
              <span className="hidden sm:inline">Search</span>
            </Button>
          </div>
        </form>

        <div className="mb-6 flex flex-wrap items-center gap-2">
          <span className="mr-1 inline-flex items-center gap-1.5 text-[10px] font-bold tracking-[.7px] text-slate-400">
            <Filter size={13} />
            FILTERS
          </span>

          <select
            aria-label="Category"
            value={category}
            onChange={event => {
              setCategory(event.target.value)
              setPage(1)
            }}
            className="h-[34px] cursor-pointer rounded-full border border-slate-200 bg-white px-3.5 text-[11px] font-medium text-slate-600 outline-none hover:border-primary/30"
          >
            <option value="">All categories</option>
            {(filterData?.categories ?? []).map(item => (
              <option key={item.key} value={item.key}>
                {item.name} ({item.active_count})
              </option>
            ))}
          </select>

          <select
            aria-label="Source"
            value={source}
            onChange={event => {
              setSource(event.target.value)
              setPage(1)
            }}
            className="h-[34px] cursor-pointer rounded-full border border-slate-200 bg-white px-3.5 text-[11px] font-medium text-slate-600 outline-none hover:border-primary/30"
          >
            <option value="">All sources</option>
            {(filterData?.sources ?? []).map(item => (
              <option key={item.source_name} value={item.source_name}>
                {item.display_name} ({item.canonical_count})
              </option>
            ))}
          </select>

          <select
            aria-label="Work mode"
            value={workMode}
            onChange={event => {
              setWorkMode(event.target.value)
              setPage(1)
            }}
            className="h-[34px] cursor-pointer rounded-full border border-slate-200 bg-white px-3.5 text-[11px] font-medium text-slate-600 outline-none hover:border-primary/30"
          >
            <option value="">All work modes</option>
            {(filterData?.work_modes ?? []).map(item => (
              <option key={item.value} value={item.value}>
                {humanize(item.value)} ({item.count})
              </option>
            ))}
          </select>

          {hasFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1 text-[10px] font-semibold text-primary hover:text-primary/70"
            >
              <X size={12} />
              Clear filters
            </button>
          )}
        </div>

        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-800">Training opportunities</h2>
            <p className="mt-1 text-[10px] text-slate-400">
              {result
                ? `${result.total.toLocaleString()} result${result.total === 1 ? '' : 's'}${search ? ` for “${search}”` : ''}`
                : 'Loading training opportunities…'}
            </p>
          </div>
        </div>

        {learningQuery.isError && (
          <div className="mb-4 flex flex-col items-start justify-between gap-3 rounded-2xl border border-red-100 bg-red-50 p-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-xs font-bold text-red-800">Couldn’t load training opportunities</p>
              <p className="mt-1 text-[11px] text-red-700/80">{learningQuery.error.message}</p>
            </div>
            <Button size="sm" variant="outline" onClick={() => void learningQuery.refetch()}>
              Try again
            </Button>
          </div>
        )}

        {learningQuery.isLoading && (
          <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }, (_, index) => (
              <div key={index} className="h-[210px] animate-pulse rounded-2xl border border-white bg-white p-4">
                <div className="flex gap-3">
                  <div className="size-11 rounded-xl bg-slate-100" />
                  <div className="flex-1 space-y-2">
                    <div className="h-3 w-3/4 rounded bg-slate-100" />
                    <div className="h-2.5 w-1/2 rounded bg-slate-50" />
                  </div>
                </div>
                <div className="mt-6 h-2 w-2/3 rounded bg-slate-50" />
                <div className="mt-4 h-6 w-1/2 rounded-full bg-slate-50" />
              </div>
            ))}
          </div>
        )}

        {!learningQuery.isLoading && !learningQuery.isError && result?.items.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center">
            <div className="mx-auto grid size-12 place-items-center rounded-2xl bg-secondary text-primary">
              <GraduationCap size={20} />
            </div>
            <h3 className="mt-4 text-sm font-bold text-slate-800">
              No training opportunities are published right now.
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-5 text-slate-500">
              {hasFilters
                ? 'No published training listings match your current search or filters.'
                : 'Check back after new training programs or courses are collected into the warehouse.'}
            </p>
            {hasFilters && (
              <Button variant="outline" size="sm" className="mt-5" onClick={resetFilters}>
                Clear filters
              </Button>
            )}
          </div>
        )}

        <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {result?.items.map(item => (
            <LearningCard key={item.opportunity_id} item={item} onSelect={() => setSelectedId(item.opportunity_id)} />
          ))}
        </div>

        {result && result.total > 0 && (
          <div className="mt-7 flex flex-col items-center justify-between gap-3 rounded-2xl border border-white bg-white px-4 py-3.5 shadow-sm sm:flex-row">
            <p className="text-[11px] text-slate-400">
              Showing{' '}
              <strong className="text-slate-700">
                {(page - 1) * result.page_size + 1}–{Math.min(page * result.page_size, result.total)}
              </strong>{' '}
              of <strong className="text-slate-700">{result.total.toLocaleString()}</strong> training opportunities
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1 || learningQuery.isFetching}
                onClick={() => setPage(current => Math.max(1, current - 1))}
              >
                <ArrowLeft size={14} />
                Previous
              </Button>
              <span className="px-2 text-[11px] text-slate-500">Page {page}</span>
              <Button
                variant="outline"
                size="sm"
                disabled={!result.has_next_page || learningQuery.isFetching}
                onClick={() => setPage(current => current + 1)}
              >
                Next
                <ArrowRight size={14} />
              </Button>
            </div>
          </div>
        )}
      </main>

      {selectedId && (
        <LearningDetailDialog
          detail={detailQuery.data}
          sources={sourcesQuery.data}
          loading={detailQuery.isLoading}
          error={detailQuery.error instanceof Error ? detailQuery.error.message : ''}
          onClose={() => setSelectedId(null)}
        />
      )}
    </div>
  )
}

function LearningCard({ item, onSelect }: { item: Opportunity; onSelect: () => void }) {
  const deadline = formatLearningDeadline(item.dates)
  const initial = (item.organization?.trim() || item.primary_source_name || 'L').charAt(0).toUpperCase()

  return (
    <article className="flex flex-col justify-between rounded-2xl border border-white bg-white p-4 shadow-[0_14px_35px_-30px_rgba(30,41,80,.38)] transition duration-200 hover:border-primary/15">
      <div>
        <div className="flex items-start gap-3">
          <div className="grid size-11 shrink-0 place-items-center rounded-[14px] bg-[#eee9fb] text-sm font-extrabold text-[#7965ba]">
            {initial}
          </div>
          <div className="min-w-0 flex-1">
            <button
              type="button"
              onClick={onSelect}
              className="line-clamp-2 text-left text-[13px] font-bold leading-5 text-slate-800 hover:text-primary"
            >
              {item.title}
            </button>{item.lifecycle?.effective_status === "unknown" && <span className="mt-1 inline-block rounded-full bg-amber-50 px-2 py-1 text-[9px] font-medium text-amber-700">Availability not confirmed</span>}
            <p className="mt-0.5 truncate text-[11px] text-slate-500">
              {item.organization || item.primary_source_name}
            </p>
          </div>
        </div>

        <div className="mt-3.5 flex flex-wrap gap-x-3 gap-y-1.5 text-[10px] text-slate-500">
          <span className="inline-flex items-center gap-1">
            <MapPin size={12} />
            {item.location?.display || 'Location not provided'}
          </span>
          <span className="inline-flex items-center gap-1">
            <CalendarClock size={12} />
            Deadline: {deadline.text}
          </span>
        </div>

        {deadline.note && (
          <p className={`mt-1 text-[9px] ${deadline.isReliable ? 'text-slate-400' : 'text-amber-700'}`}>
            {deadline.note}
          </p>
        )}

        {item.applicant_eligibility_raw && (
          <p className="mt-2 line-clamp-2 text-[10px] leading-4 text-slate-600">
            <strong className="font-semibold text-slate-700">Eligibility:</strong> {item.applicant_eligibility_raw}
          </p>
        )}

        <div className="mt-3 flex flex-wrap gap-1.5">
          {item.work_modes?.map(mode => (
            <Tag key={mode}>{humanize(mode)}</Tag>
          ))}
          {item.required_skills?.slice(0, 4).map(skill => (
            <Tag key={skill} tone="violet">
              {skill}
            </Tag>
          ))}
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <span className="inline-flex items-center gap-1.5 text-[9px] font-medium text-slate-400">
          <Building2 size={12} />
          {item.primary_source_name}
        </span>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onSelect}
            className="text-[10px] font-semibold text-slate-600 hover:text-primary"
          >
            Details
          </button>
          <a
            href={item.primary_source_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 rounded-lg bg-primary/10 px-2.5 py-1.5 text-[10px] font-semibold text-primary hover:bg-primary hover:text-white"
          >
            View at source <ExternalLink size={11} />
          </a>
        </div>
      </div>
    </article>
  )
}

function LearningDetailDialog({
  detail,
  sources,
  loading,
  error,
  onClose,
}: {
  detail?: OpportunityDetail
  sources?: LearningSourceItem[]
  loading: boolean
  error: string
  onClose: () => void
}) {
  const deadline = detail ? formatLearningDeadline(detail.dates) : null

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-5"
      onMouseDown={event => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label="Training details"
        className="max-h-[92vh] w-full max-w-[700px] overflow-auto rounded-t-[26px] bg-[#fbfbfe] shadow-2xl sm:rounded-[26px]"
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur sm:px-7">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-primary"
          >
            <ArrowLeft size={14} />
            Back to learning
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close training details"
            className="grid size-8 place-items-center rounded-full bg-slate-100 text-slate-500 hover:bg-slate-200"
          >
            <X size={16} />
          </button>
        </div>

        {loading && (
          <div className="space-y-4 p-7">
            <div className="h-5 w-2/3 animate-pulse rounded bg-slate-200" />
            <div className="h-4 w-1/2 animate-pulse rounded bg-slate-100" />
            <div className="h-40 animate-pulse rounded-2xl bg-slate-100" />
          </div>
        )}

        {!loading && error && (
          <div className="p-8 text-center">
            <h2 className="text-sm font-bold text-slate-800">Couldn’t load this training opportunity</h2>
            <p className="mt-2 text-xs text-slate-500">{error}</p>
          </div>
        )}

        {!loading && !error && detail && deadline && (
          <div className="p-5 sm:p-7">
            <p className="text-[10px] font-semibold uppercase tracking-[.8px] text-primary">
              {detail.organization || detail.primary_source_name}
            </p>
            <h2 className="mt-1 font-display text-2xl font-extrabold leading-tight tracking-[-.8px] text-slate-900">
              {detail.title}
            </h2>{detail.lifecycle?.effective_status === "unknown" && <p className="mt-2 text-xs font-medium text-amber-700">Availability not confirmed. Check the original source before applying.</p>}
            <p className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-500">
              <span className="inline-flex items-center gap-1">
                <MapPin size={13} />
                {detail.location?.display || 'Location not provided'}
              </span>
              <span>Published: {formatShortDate(detail.dates.published_at) || 'Not provided'}</span>
            </p>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-100 bg-white p-3.5">
                <p className="text-[9px] font-semibold uppercase tracking-[.65px] text-slate-400">
                  Application deadline
                </p>
                <p className="mt-1.5 text-[11px] font-semibold text-slate-700">{deadline.text}</p>
                {deadline.note && (
                  <p className={`mt-1 text-[10px] ${deadline.isReliable ? 'text-slate-400' : 'text-amber-700'}`}>
                    {deadline.note}
                  </p>
                )}
              </div>

              <div className="rounded-xl border border-slate-100 bg-white p-3.5">
                <p className="text-[9px] font-semibold uppercase tracking-[.65px] text-slate-400">
                  Eligibility
                </p>
                <p className="mt-1.5 text-[11px] font-semibold text-slate-700">
                  {detail.applicant_eligibility_raw || 'Not provided'}
                </p>
              </div>
            </div>

            {detail.work_modes && detail.work_modes.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-1.5">
                {detail.work_modes.map(mode => (
                  <Tag key={mode}>{humanize(mode)}</Tag>
                ))}
              </div>
            )}

            <section className="mt-6">
              <h3 className="text-sm font-bold text-slate-800">Overview</h3>
              {detail.description ? (
                <p className="mt-2 whitespace-pre-line text-xs leading-6 text-slate-600">{detail.description}</p>
              ) : (
                <p className="mt-2 text-xs text-slate-400">No description was provided by the source.</p>
              )}
            </section>

            {detail.required_skills && detail.required_skills.length > 0 && (
              <section className="mt-6">
                <h3 className="text-sm font-bold text-slate-800">Skills mentioned</h3>
                <div className="mt-2 flex flex-wrap gap-2">
                  {detail.required_skills.map(skill => (
                    <Tag key={skill} tone="violet">
                      {skill}
                    </Tag>
                  ))}
                </div>
              </section>
            )}

            <section className="mt-7 rounded-2xl border border-slate-100 bg-white p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h3 className="text-xs font-bold text-slate-800">Enroll at source</h3>
                  <p className="mt-1 text-[10px] text-slate-400">
                    Source: {detail.primary_source_name}
                  </p>
                </div>
                <a
                  href={detail.sources?.primary_source_url || detail.primary_source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-[10px] font-semibold text-white hover:bg-primary/90"
                >
                  Open source link <ExternalLink size={12} />
                </a>
              </div>

              {sources && sources.length > 0 && (
                <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
                  {sources.map(item => (
                    <a
                      key={item.source_listing_id}
                      href={item.external_application_url_raw || item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center justify-between rounded-lg px-2 py-2 text-[10px] text-slate-500 hover:bg-slate-50 hover:text-primary"
                    >
                      <span>
                        {item.source_display_name || item.source_name}
                        {item.is_primary_source && (
                          <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-[8px] font-semibold text-emerald-600">
                            Primary
                          </span>
                        )}
                      </span>
                      <ExternalLink size={12} />
                    </a>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}
      </section>
    </div>
  )
}

function Tag({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'violet' }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-1 text-[9px] font-semibold ${
        tone === 'violet' ? 'bg-primary/10 text-primary' : 'bg-slate-100 text-slate-600'
      }`}
    >
      {children}
    </span>
  )
}

function humanize(value: string) {
  return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, character => character.toUpperCase())
}

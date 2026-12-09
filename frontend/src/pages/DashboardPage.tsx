import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  Bookmark,
  BriefcaseBusiness,
  CheckCircle2,
  CircleHelp,
  Clock3,
  Compass,
  Database,
  RefreshCw,
  Sparkles,
  UserRound,
} from 'lucide-react'
import { AppHeader } from '../components/AppHeader'
import { useAuth } from '../auth'
import {
  apiGet,
  type AuthUser,
  type CareerProfile,
  type DataPulseOverview,
  type InsightsOverview,
  type PagedResult,
  type RecommendationFeed,
  type SavedOpportunity,
} from '../api'
import {
  computeProfileCompleteness,
  formatDashboardTimestamp,
  summarizeSavedStatuses,
} from '../lib/dashboard'
import { RecommendationCard } from './RecommendationsPage'
import { Button } from '../components/ui/button'

const quickLinks = [
  {
    to: '/app/explore',
    title: 'Explore',
    description: 'Search and filter verified jobs, internships, and programs.',
    icon: Compass,
  },
  {
    to: '/app/recommendations',
    title: 'Recommendations',
    description: 'Review ranked matches and skill-gap notes for your profile.',
    icon: Sparkles,
  },
  {
    to: '/app/saved',
    title: 'Saved',
    description: 'Track application statuses and notes across your shortlist.',
    icon: Bookmark,
  },
  {
    to: '/app/profile',
    title: 'Profile',
    description: 'Keep your skills, roles, and work preferences up to date.',
    icon: UserRound,
  },
  {
    to: '/app/insights',
    title: 'Insights',
    description: 'Inspect demand trends, top skills, and category breakdowns.',
    icon: Activity,
  },
  {
    to: '/app/data-pulse',
    title: 'Data Pulse',
    description: 'Check source collection runs and warehouse refresh timestamps.',
    icon: Database,
  },
] as const

export function DashboardPage() {
  const { session } = useAuth()
  const navigate = useNavigate()
  const token = session?.access_token ?? ''

  const meQuery = useQuery({
    queryKey: ['current-user'],
    queryFn: ({ signal }) => apiGet<AuthUser>('users/me', token, signal),
    enabled: !!token,
  })

  const profileQuery = useQuery({
    queryKey: ['career-profile'],
    queryFn: ({ signal }) => apiGet<CareerProfile>('users/me/profile', token, signal),
    enabled: !!token,
  })

  const savedQuery = useQuery({
    queryKey: ['saved-opportunities'],
    queryFn: ({ signal }) =>
      apiGet<PagedResult<SavedOpportunity>>('users/me/saved?page=1&page_size=100', token, signal),
    enabled: !!token,
  })

  const recommendationsQuery = useQuery({
    queryKey: ['recommendations', 'dashboard-top-3'],
    queryFn: ({ signal }) =>
      apiGet<RecommendationFeed>('recommendations?page=1&page_size=3', token, signal),
    enabled: !!token,
  })

  const insightsQuery = useQuery({
    queryKey: ['insights-overview', ''],
    queryFn: ({ signal }) => apiGet<InsightsOverview>('insights/overview', token, signal),
    enabled: !!token,
  })

  const pulseQuery = useQuery({
    queryKey: ['data-pulse-overview'],
    queryFn: ({ signal }) => apiGet<DataPulseOverview>('data-pulse', token, signal),
    enabled: !!token,
  })

  const user = meQuery.data ?? session?.user ?? null
  const completeness = profileQuery.data ? computeProfileCompleteness(profileQuery.data) : null
  const savedItems = savedQuery.data?.items ?? []
  const savedStatusCounts = summarizeSavedStatuses(savedItems)
  const recommendations = recommendationsQuery.data

  return (
    <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
      <AppHeader />

      <main className="mx-auto max-w-[1440px] px-5 pb-16 pt-8 sm:px-8 sm:pt-10">
        {/* Greeting and identity */}
        <section
          aria-labelledby="dashboard-greeting-heading"
          className="relative mb-6 overflow-hidden rounded-[26px] bg-[#22213e] px-6 py-7 text-white sm:px-9 sm:py-9"
        >
          <div className="pointer-events-none absolute -right-12 -top-36 size-[370px] rounded-full bg-[#7164d2]/40 blur-3xl" />
          <div className="pointer-events-none absolute bottom-[-160px] right-[34%] size-[270px] rounded-full bg-[#73c5a0]/15 blur-3xl" />

          <div className="relative z-10 flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[9px] font-bold tracking-[1px] text-[#c8c2ff]">
                <Sparkles size={12} />
                YOUR WORKSPACE
              </span>

              {meQuery.isLoading && !user ? (
                <div className="mt-4 space-y-2">
                  <div className="h-9 w-64 animate-pulse rounded-xl bg-white/10" />
                  <div className="h-4 w-48 animate-pulse rounded bg-white/10" />
                </div>
              ) : (
                <>
                  <h1
                    id="dashboard-greeting-heading"
                    className="mt-4 font-display text-[30px] font-extrabold leading-[1.12] tracking-[-1.1px] sm:text-[38px]"
                  >
                    Welcome back, <span className="text-[#bdb5ff]">{user?.full_name || 'there'}.</span>
                  </h1>
                  <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-white/65">
                    <span className="inline-flex items-center gap-1.5">
                      <Clock3 size={13} />
                      Last login: {formatDashboardTimestamp(user?.last_login_at, 'First active session')}
                    </span>
                    {meQuery.isError && (
                      <button
                        type="button"
                        onClick={() => void meQuery.refetch()}
                        className="inline-flex items-center gap-1 font-semibold text-[#c8c2ff] underline hover:text-white"
                      >
                        Retry identity check
                      </button>
                    )}
                  </p>
                </>
              )}
            </div>

            <div className="flex flex-wrap gap-2.5">
              <Link
                to="/app/explore"
                className="inline-flex h-10 items-center gap-2 rounded-xl bg-primary px-4 text-xs font-semibold text-white transition hover:bg-primary/90"
              >
                <BriefcaseBusiness size={15} />
                Explore opportunities
              </Link>
              <Link
                to="/app/profile"
                className="inline-flex h-10 items-center gap-2 rounded-xl border border-white/15 bg-white/10 px-4 text-xs font-semibold text-white transition hover:bg-white/15"
              >
                <UserRound size={15} />
                Update profile
              </Link>
            </div>
          </div>
        </section>

        {/* Top summary grid: Profile completeness, Saved summary, Market snapshot, Data freshness */}
        <div className="mb-7 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {/* Profile completeness */}
          <DashboardBlock
            title="Profile completeness"
            subtitle="Career profile & skills"
            loading={profileQuery.isLoading}
            error={profileQuery.isError ? profileQuery.error.message : undefined}
            onRetry={() => void profileQuery.refetch()}
          >
            {completeness && (
              <div>
                <div className="flex items-baseline justify-between">
                  <strong className="font-display text-3xl font-extrabold tracking-[-1px] text-slate-900">
                    {completeness.percentage}%
                  </strong>
                  <span className="text-[11px] font-semibold text-slate-500">
                    {completeness.completed} of {completeness.total} fields
                  </span>
                </div>
                <div className="mt-2.5 h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-primary transition-all"
                    style={{ width: `${completeness.percentage}%` }}
                  />
                </div>
                {completeness.missing.length === 0 ? (
                  <p className="mt-3 flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
                    <CheckCircle2 size={14} />
                    All 14 profile items are filled in.
                  </p>
                ) : (
                  <div className="mt-3">
                    <p className="text-[10px] font-semibold text-slate-500">
                      Missing items ({completeness.missing.length}):
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {completeness.missing.slice(0, 5).map(item => (
                        <Link
                          key={item.key}
                          to="/app/profile"
                          className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[10px] font-semibold text-amber-800 hover:bg-amber-100"
                        >
                          + {item.label}
                        </Link>
                      ))}
                      {completeness.missing.length > 5 && (
                        <Link
                          to="/app/profile"
                          className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-semibold text-slate-600 hover:text-primary"
                        >
                          +{completeness.missing.length - 5} more
                        </Link>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}
          </DashboardBlock>

          {/* Saved summary */}
          <DashboardBlock
            title="Saved opportunities"
            subtitle="Application status breakdown"
            loading={savedQuery.isLoading}
            error={savedQuery.isError ? savedQuery.error.message : undefined}
            onRetry={() => void savedQuery.refetch()}
          >
            {savedQuery.data && (
              savedItems.length === 0 ? (
                <div className="flex flex-col justify-between gap-3">
                  <p className="text-xs leading-5 text-slate-500">
                    No saved opportunities yet. Bookmark roles while exploring to track them here.
                  </p>
                  <Link
                    to="/app/explore"
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                  >
                    Browse opportunities <ArrowRight size={12} />
                  </Link>
                </div>
              ) : (
                <div>
                  <div className="flex items-baseline justify-between">
                    <strong className="font-display text-3xl font-extrabold tracking-[-1px] text-slate-900">
                      {savedQuery.data.total.toLocaleString()}
                    </strong>
                    <Link
                      to="/app/saved"
                      className="text-[11px] font-semibold text-primary hover:underline"
                    >
                      Manage shortlist
                    </Link>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {savedStatusCounts.map(entry => (
                      <Link
                        key={entry.status}
                        to="/app/saved"
                        className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-semibold text-slate-700 hover:bg-primary/10 hover:text-primary"
                      >
                        <span>{entry.label}</span>
                        <span className="rounded-full bg-white px-1.5 py-0.5 text-[9px] font-bold text-slate-800">
                          {entry.count}
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              )
            )}
          </DashboardBlock>

          {/* Market snapshot */}
          <DashboardBlock
            title="Market snapshot"
            subtitle="Source: GET /api/v1/insights/overview"
            loading={insightsQuery.isLoading}
            error={insightsQuery.isError ? insightsQuery.error.message : undefined}
            onRetry={() => void insightsQuery.refetch()}
          >
            {insightsQuery.data && (
              <div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <span className="block text-[10px] text-slate-400">Active roles</span>
                    <strong className="font-display text-2xl font-extrabold text-slate-900">
                      {insightsQuery.data.active_canonical_opportunities.toLocaleString()}
                    </strong>
                  </div>
                  <div>
                    <span className="block text-[10px] text-slate-400">Salary disclosed</span>
                    <strong className="font-display text-2xl font-extrabold text-slate-900">
                      {insightsQuery.data.disclosed_salary_opportunities.toLocaleString()}
                    </strong>
                  </div>
                </div>
                <p className="mt-3 text-[10px] text-slate-500">
                  {insightsQuery.data.total_canonical_opportunities.toLocaleString()} canonical records tracked in the warehouse.
                </p>
                <Link
                  to="/app/insights"
                  className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                >
                  Open market insights <ArrowRight size={12} />
                </Link>
              </div>
            )}
          </DashboardBlock>

          {/* Data freshness */}
          <DashboardBlock
            title="Data freshness"
            subtitle="Source: GET /api/v1/data-pulse"
            loading={pulseQuery.isLoading}
            error={pulseQuery.isError ? pulseQuery.error.message : undefined}
            onRetry={() => void pulseQuery.refetch()}
          >
            {pulseQuery.data && (
              <div>
                <span className="block text-[10px] text-slate-400">Canonical opportunities</span>
                <strong className="font-display text-2xl font-extrabold text-slate-900">
                  {pulseQuery.data.total_canonical_opportunities.toLocaleString()}
                </strong>
                <p className="mt-2.5 text-[10px] text-slate-500">
                  Last successful collection:{' '}
                  <strong className="font-semibold text-slate-700">
                    {formatDashboardTimestamp(pulseQuery.data.last_successful_collection_at, 'Not recorded')}
                  </strong>
                </p>
                <Link
                  to="/app/data-pulse"
                  className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                >
                  Inspect pipeline status <ArrowRight size={12} />
                </Link>
              </div>
            )}
          </DashboardBlock>
        </div>

        {/* Top recommendations */}
        <section aria-labelledby="dashboard-recommendations-heading" className="mb-8">
          <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h2 id="dashboard-recommendations-heading" className="text-sm font-bold text-slate-800">
                Top recommendations
              </h2>
              <p className="mt-1 text-[11px] text-slate-400">
                Your top 3 matched opportunities from the warehouse.
              </p>
            </div>
            <Link
              to="/app/recommendations"
              className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
            >
              See all recommendations <ArrowRight size={13} />
            </Link>
          </div>

          {recommendationsQuery.isLoading && (
            <div className="space-y-3">
              {[0, 1, 2].map(index => (
                <div key={index} className="h-40 animate-pulse rounded-2xl border border-white bg-white p-5" />
              ))}
            </div>
          )}

          {recommendationsQuery.isError && (
            <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-rose-100 bg-rose-50 p-4 sm:flex-row sm:items-center">
              <div>
                <p className="text-xs font-bold text-rose-800">Couldn’t load recommendations</p>
                <p className="mt-1 text-[11px] text-rose-700/80">{recommendationsQuery.error.message}</p>
              </div>
              <Button size="sm" variant="outline" onClick={() => void recommendationsQuery.refetch()}>
                <RefreshCw size={13} />
                Try again
              </Button>
            </div>
          )}

          {!recommendationsQuery.isLoading && !recommendationsQuery.isError && recommendations && (
            <>
              {!recommendations.is_personalized && recommendations.fallback_reason && (
                <div className="mb-4 flex flex-col justify-between gap-3 rounded-2xl border border-amber-100 bg-amber-50/80 px-4 py-3.5 sm:flex-row sm:items-center">
                  <div className="flex items-center gap-3">
                    <span className="grid size-9 place-items-center rounded-xl bg-white text-amber-600">
                      <CircleHelp size={17} />
                    </span>
                    <span>
                      <strong className="block text-xs font-bold text-amber-900">
                        General feed shown
                      </strong>
                      <small className="mt-0.5 block text-[11px] text-amber-800/80">
                        {recommendations.fallback_reason}
                      </small>
                    </span>
                  </div>
                  <Link
                    to="/app/profile"
                    className="inline-flex h-9 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-amber-200 bg-white px-3 text-[11px] font-semibold text-amber-800 hover:bg-amber-50"
                  >
                    Complete your profile <ArrowRight size={12} />
                  </Link>
                </div>
              )}

              {recommendations.results.items.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-12 text-center">
                  <p className="text-sm font-bold text-slate-800">
                    No recommendations yet. Add skills to your profile.
                  </p>
                  <p className="mx-auto mt-1 max-w-md text-xs text-slate-500">
                    Once you add skills and preferences, or when active listings are available, top matches will appear here.
                  </p>
                  <Link
                    to="/app/profile"
                    className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-4 text-xs font-semibold text-white hover:bg-primary/90"
                  >
                    Go to profile <ArrowRight size={13} />
                  </Link>
                </div>
              ) : (
                <div className="space-y-3.5">
                  {recommendations.results.items.slice(0, 3).map((item, index) => (
                    <RecommendationCard
                      key={item.opportunity.opportunity_id}
                      item={item}
                      rank={index + 1}
                      onOpen={() => navigate(`/app/opportunities/${item.opportunity.opportunity_id}`)}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </section>

        {/* Navigation cards */}
        <section aria-labelledby="dashboard-navigation-heading">
          <div className="mb-4">
            <h2 id="dashboard-navigation-heading" className="text-sm font-bold text-slate-800">
              Navigate MATCHPOINT
            </h2>
            <p className="mt-1 text-[11px] text-slate-400">
              Jump straight to any section of the platform.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {quickLinks.map(item => {
              const Icon = item.icon
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className="group flex items-start gap-3.5 rounded-2xl border border-white bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-primary/20"
                >
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-primary/8 text-primary">
                    <Icon size={18} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <strong className="flex items-center justify-between text-xs font-bold text-slate-800 group-hover:text-primary">
                      {item.title}
                      <ArrowRight size={13} className="text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-primary" />
                    </strong>
                    <small className="mt-1 block text-[11px] leading-4 text-slate-500">
                      {item.description}
                    </small>
                  </span>
                </Link>
              )
            })}
          </div>
        </section>
      </main>
    </div>
  )
}

function DashboardBlock({
  title,
  subtitle,
  loading,
  error,
  onRetry,
  children,
}: {
  title: string
  subtitle: string
  loading: boolean
  error?: string
  onRetry: () => void
  children: ReactNode
}) {
  return (
    <section className="flex flex-col justify-between rounded-2xl border border-white bg-white p-5 shadow-sm">
      <div>
        <div className="mb-3">
          <h2 className="text-xs font-bold text-slate-800">{title}</h2>
          <p className="mt-0.5 text-[10px] text-slate-400">{subtitle}</p>
        </div>

        {loading && (
          <div className="space-y-2.5 py-1">
            <div className="h-8 w-24 animate-pulse rounded-lg bg-slate-100" />
            <div className="h-3 w-full animate-pulse rounded bg-slate-50" />
            <div className="h-3 w-2/3 animate-pulse rounded bg-slate-50" />
          </div>
        )}

        {!loading && error && (
          <div className="rounded-xl border border-rose-100 bg-rose-50 p-3">
            <p className="text-[11px] font-medium text-rose-700">{error}</p>
            <button
              type="button"
              onClick={onRetry}
              className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
            >
              <RefreshCw size={11} />
              Try again
            </button>
          </div>
        )}

        {!loading && !error && children}
      </div>
    </section>
  )
}

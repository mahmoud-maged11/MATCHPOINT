import { AppHeader } from "../components/AppHeader"
import { useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowDownRight, ArrowUpRight, BriefcaseBusiness, Building2, Database, MapPin } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useAuth } from '../auth'
import { apiGet, type InsightsOverview } from '../api'

interface CategoryInsight { category_key: string; category_name: string; canonical_opportunity_count: number; active_opportunity_count: number }
interface SkillInsight { skill_key: string; skill_name: string; skill_group: string | null; canonical_opportunity_count: number; active_opportunity_count: number; share_of_opportunities_with_skills: number | null }
interface TrendPoint { published_date: string; opportunity_type: string; canonical_opportunity_count: number }
interface LocationInsight { location_key: string; location_display: string; canonical_opportunity_count: number; active_opportunity_count: number }
interface OrganizationInsight { organization_key: string; organization_name: string; canonical_opportunity_count: number; active_opportunity_count: number }
interface SourceInsight { source_name: string; source_display_name: string; total_source_listings: number; canonical_opportunities_contributed: number; primary_active_opportunities: number }
interface WorkModeInsights { work_modes: { work_mode: string; is_unreported_bucket: boolean; canonical_opportunity_count: number; active_opportunity_count: number }[]; employment_types: { employment_type: string; is_unreported_bucket: boolean; canonical_opportunity_count: number; active_opportunity_count: number }[] }

const chartColors = ['#7164d2', '#63b995', '#e8a474', '#6d9bd2', '#ce7fa0', '#9e8ccc']
const tooltipStyle = { border: '1px solid #ecebf4', borderRadius: 12, fontSize: 11, boxShadow: '0 8px 24px rgba(31,37,67,.08)' }

export function InsightsPage() {
  const { session } = useAuth()
  const token = session?.access_token ?? ''
  const [category, setCategory] = useState('')
  const catQuery = category ? `&category_key=${encodeURIComponent(category)}` : ''
  const overview = useQuery({ queryKey: ['insights-overview', category], queryFn: ({ signal }) => apiGet<InsightsOverview>(`insights/overview${category ? `?category_key=${encodeURIComponent(category)}` : ''}`, token, signal), enabled: !!token })
  const categories = useQuery({ queryKey: ['insights-categories'], queryFn: ({ signal }) => apiGet<CategoryInsight[]>('insights/categories?limit=30', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const skills = useQuery({ queryKey: ['insights-skills', category], queryFn: ({ signal }) => apiGet<SkillInsight[]>(`insights/skills?limit=12${catQuery}`, token, signal), enabled: !!token })
  const trends = useQuery({ queryKey: ['insights-trends'], queryFn: ({ signal }) => apiGet<TrendPoint[]>('insights/trends?days=90', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const locations = useQuery({ queryKey: ['insights-locations'], queryFn: ({ signal }) => apiGet<LocationInsight[]>('insights/locations?limit=8', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const organizations = useQuery({ queryKey: ['insights-organizations'], queryFn: ({ signal }) => apiGet<OrganizationInsight[]>('insights/organizations?limit=5', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const sources = useQuery({ queryKey: ['insights-sources'], queryFn: ({ signal }) => apiGet<SourceInsight[]>('insights/sources', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const workModes = useQuery({ queryKey: ['insights-work-modes'], queryFn: ({ signal }) => apiGet<WorkModeInsights>('insights/work-modes', token, signal), enabled: !!token, staleTime: 5 * 60_000 })

  const trendData = useMemo(() => {
    const grouped = new Map<string, number>()
    for (const point of trends.data ?? []) grouped.set(point.published_date, (grouped.get(point.published_date) ?? 0) + point.canonical_opportunity_count)
    return [...grouped.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([date, count]) => ({ date: new Date(`${date}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }), count }))
  }, [trends.data])
  const modeData = useMemo(() => (workModes.data?.work_modes ?? []).filter(item => !item.is_unreported_bucket && item.work_mode !== 'unknown').map(item => ({ name: humanize(item.work_mode), value: item.canonical_opportunity_count })), [workModes.data])
  const employmentData = useMemo(() => (workModes.data?.employment_types ?? []).filter(item => !item.is_unreported_bucket && item.employment_type !== 'unknown').map(item => ({ name: humanize(item.employment_type), value: item.canonical_opportunity_count })), [workModes.data])
  const overviewData = overview.data

  return <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
    <AppHeader />
    <main className="mx-auto max-w-[1440px] px-5 pb-16 pt-9 sm:px-8 sm:pt-12">
      <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary"><Activity size={13} />MARKET SNAPSHOT</div><h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">Opportunity <span className="text-primary">insights.</span></h1><p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">Explore hiring trends, in-demand skills, and where opportunities are appearing.</p></div><label className="flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-[11px] text-slate-500"><span>Category</span><select value={category} onChange={event => setCategory(event.target.value)} className="max-w-[190px] cursor-pointer bg-transparent font-semibold text-slate-700 outline-none"><option value="">All categories</option>{(categories.data ?? []).map(item => <option value={item.category_key} key={item.category_key}>{item.category_name}</option>)}</select></label></div>
      {overview.isError && <div className="mb-5 flex items-center justify-between rounded-2xl border border-rose-100 bg-white p-4 text-xs text-rose-700"><span>{overview.error.message}</span><button onClick={() => overview.refetch()} className="font-semibold">Try again</button></div>}
      {overviewData && <>
        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><MetricCard label="Active opportunities" value={overviewData.active_canonical_opportunities} hint={`${overviewData.total_canonical_opportunities.toLocaleString()} total tracked`} icon={<BriefcaseBusiness size={16} />} tone="violet" /><MetricCard label="Source listings" value={overviewData.total_source_listings} hint={`${overviewData.multi_source_opportunities.toLocaleString()} appear on multiple sources`} icon={<Activity size={16} />} tone="mint" /><MetricCard label="Salary disclosed" value={overviewData.disclosed_salary_opportunities} hint={`${percent(overviewData.disclosed_salary_opportunities, overviewData.total_canonical_opportunities)}% of tracked roles`} icon={<ArrowUpRight size={16} />} tone="peach" /><MetricCard label="Expired or closed" value={overviewData.expired_canonical_opportunities + overviewData.closed_canonical_opportunities} hint={`${overviewData.unknown_status_canonical_opportunities.toLocaleString()} with unknown status`} icon={<ArrowDownRight size={16} />} tone="blue" /></div>
        <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]"><Panel title="Publishing activity" subtitle="Canonical opportunities published over the last 90 days" loading={trends.isLoading} error={trends.error?.message}><div className="h-[285px]">{trendData.length ? <ResponsiveContainer width="100%" height="100%"><AreaChart data={trendData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}><defs><linearGradient id="insightTrend" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#7164d2" stopOpacity={0.22} /><stop offset="95%" stopColor="#7164d2" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#f0eff5" vertical={false} /><XAxis dataKey="date" tickLine={false} axisLine={false} tick={{ fill: '#9ca3b4', fontSize: 10 }} minTickGap={24} /><YAxis tickLine={false} axisLine={false} tick={{ fill: '#9ca3b4', fontSize: 10 }} /><Tooltip contentStyle={tooltipStyle} /><Area type="monotone" dataKey="count" name="Opportunities" stroke="#7164d2" strokeWidth={2.5} fill="url(#insightTrend)" /></AreaChart></ResponsiveContainer> : <ChartEmpty />}</div></Panel>
          <Panel title="Work mode" subtitle="Counts overlap when a listing supports multiple modes" loading={workModes.isLoading} error={workModes.error?.message}><HorizontalInsightChart items={modeData} /></Panel>
          <Panel title="Employment type" subtitle="Active work arrangements across current listings" loading={workModes.isLoading} error={workModes.error?.message}><HorizontalInsightChart items={employmentData} /></Panel></div>
        <div className="mt-4 grid gap-4 xl:grid-cols-2"><Panel title="In-demand skills" subtitle={category ? 'Most requested skills in this category' : 'Skills appearing most often in active listings'} loading={skills.isLoading} error={skills.error?.message}><div className="h-[350px]">{skills.data?.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={skills.data.slice(0, 10)} layout="vertical" margin={{ top: 4, right: 24, left: 8, bottom: 4 }}><CartesianGrid stroke="#f0eff5" horizontal={false} /><XAxis type="number" tickLine={false} axisLine={false} tick={{ fill: '#9ca3b4', fontSize: 10 }} /><YAxis type="category" dataKey="skill_name" width={112} tickLine={false} axisLine={false} tick={{ fill: '#687084', fontSize: 10 }} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="active_opportunity_count" name="Active roles" fill="#7164d2" radius={[0, 6, 6, 0]} barSize={17} /></BarChart></ResponsiveContainer> : <ChartEmpty />}</div></Panel>
          <Panel title="Opportunity by category" subtitle="Active roles across the largest categories" loading={categories.isLoading} error={categories.error?.message}><div className="h-[350px]">{categories.data?.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={categories.data.slice(0, 10)} layout="vertical" margin={{ top: 4, right: 24, left: 8, bottom: 4 }}><CartesianGrid stroke="#f0eff5" horizontal={false} /><XAxis type="number" tickLine={false} axisLine={false} tick={{ fill: '#9ca3b4', fontSize: 10 }} /><YAxis type="category" dataKey="category_name" width={112} tickLine={false} axisLine={false} tick={{ fill: '#687084', fontSize: 10 }} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="active_opportunity_count" name="Active roles" fill="#63b995" radius={[0, 6, 6, 0]} barSize={17} /></BarChart></ResponsiveContainer> : <ChartEmpty />}</div></Panel></div>
        <div className="mt-4 grid gap-4 xl:grid-cols-3"><Panel title="Top locations" subtitle="Where active roles are listed" loading={locations.isLoading} error={locations.error?.message}><RankList items={(locations.data ?? []).map(item => ({ name: item.location_display, count: item.active_opportunity_count, detail: item.canonical_opportunity_count !== item.active_opportunity_count ? `${item.canonical_opportunity_count.toLocaleString()} total` : undefined }))} icon={<MapPin size={13} />} /></Panel><Panel title="Organizations hiring" subtitle="Employers with the most active listings" loading={organizations.isLoading} error={organizations.error?.message}><RankList items={(organizations.data ?? []).map(item => ({ name: item.organization_name, count: item.active_opportunity_count, detail: `${item.canonical_opportunity_count.toLocaleString()} total` }))} icon={<Building2 size={13} />} /></Panel><Panel title="Opportunity sources" subtitle="Canonical roles contributed by each source" loading={sources.isLoading} error={sources.error?.message}><RankList items={(sources.data ?? []).map(item => ({ name: item.source_display_name, count: item.canonical_opportunities_contributed, detail: `${item.primary_active_opportunities.toLocaleString()} active · ${item.total_source_listings.toLocaleString()} listings` }))} icon={<Database size={13} />} /></Panel></div>
        <p className="mt-5 rounded-xl border border-slate-200/70 bg-white/70 px-4 py-3 text-[10px] leading-5 text-slate-500">{overviewData.dataset_scope_note}</p>
      </>}
      {overview.isLoading && <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map(item => <div key={item} className="h-28 animate-pulse rounded-2xl bg-white" />)}</div>}
      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="powerbi-heading">
        <div className="mb-5">
          <h2 id="powerbi-heading" className="font-display text-xl font-bold text-slate-900">
            Power BI Analytical Snapshots
          </h2>
          <p className="mt-2 text-sm text-slate-500">
            Market intelligence dashboards built in Power BI using MatchPoint warehouse data.
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Captured on December 12, 2026. Static snapshots; filters are not interactive and data does not refresh automatically.
          </p>
        </div>
        <div className="grid gap-5 xl:grid-cols-2">
          {[
            { title: 'Market Overview', file: 'market-overview.png' },
            { title: 'Students & Fresh Graduates', file: 'students-fresh-graduates.png' }
          ].map(report => (
            <article key={report.file} className="overflow-hidden rounded-xl border border-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-2 p-4">
                <h3 className="text-sm font-bold text-slate-800">{report.title}</h3>
                <a
                  href={`${import.meta.env.BASE_URL}powerbi/${report.file}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs font-semibold text-primary hover:underline"
                >
                  View full size
                </a>
              </div>
              <a
                href={`${import.meta.env.BASE_URL}powerbi/${report.file}`}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`View ${report.title} at full size`}
              >
                <img
                  src={`${import.meta.env.BASE_URL}powerbi/${report.file}`}
                  alt={`${report.title} Power BI dashboard snapshot`}
                  className="block h-auto w-full"
                  loading="lazy"
                />
              </a>
            </article>
          ))}
        </div>
      </section>
    </main>
  </div>
}

function MetricCard({ label, value, hint, icon, tone }: { label: string; value: number; hint: string; icon: ReactNode; tone: string }) { const tones: Record<string, string> = { violet: 'bg-violet-50 text-violet-600', mint: 'bg-emerald-50 text-emerald-600', peach: 'bg-orange-50 text-orange-600', blue: 'bg-blue-50 text-blue-600' }; return <article className="rounded-2xl border border-white bg-white p-4 shadow-sm"><div className="flex items-center justify-between"><span className="text-[10px] font-semibold text-slate-500">{label}</span><span className={`grid size-8 place-items-center rounded-xl ${tones[tone]}`}>{icon}</span></div><strong className="mt-3 block font-display text-2xl font-extrabold tracking-[-.8px] text-slate-900">{value.toLocaleString()}</strong><p className="mt-1 text-[9px] text-slate-400">{hint}</p></article> }
function Panel({ title, subtitle, loading, error, children }: { title: string; subtitle: string; loading: boolean; error?: string; children: ReactNode }) { return <section className="rounded-2xl border border-white bg-white p-4 shadow-sm sm:p-5"><div className="mb-3"><h2 className="text-xs font-bold text-slate-800">{title}</h2><p className="mt-1 text-[9px] text-slate-400">{subtitle}</p></div>{loading ? <div className="h-[285px] animate-pulse rounded-xl bg-slate-50" /> : error ? <div className="grid h-[285px] place-items-center text-center text-xs text-rose-600">{error}</div> : children}</section> }
function RankList({ items, icon }: { items: { name: string; count: number; detail?: string }[]; icon: ReactNode }) { if (!items.length) return <ChartEmpty />; const max = Math.max(...items.map(item => item.count), 1); return <div className="space-y-4 py-2">{items.slice(0, 8).map((item, index) => <div key={item.name} className="grid grid-cols-[20px_1fr_auto] items-center gap-2"><span className="grid size-6 place-items-center rounded-lg bg-slate-50 text-slate-400">{icon}</span><div className="min-w-0"><div className="flex items-center justify-between gap-2"><span className="truncate text-[10px] font-semibold text-slate-700">{item.name}</span><strong className="text-[10px] text-slate-700">{item.count.toLocaleString()}</strong></div><div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full" style={{ width: `${Math.max((item.count / max) * 100, 2)}%`, background: chartColors[index % chartColors.length] }} /></div></div><small className="w-14 text-right text-[8px] text-slate-400">{item.detail ?? 'active roles'}</small></div>)}</div> }
function ChartEmpty() { return <div className="grid h-full min-h-[180px] place-items-center text-[11px] text-slate-400">No data available for this view.</div> }
function HorizontalInsightChart({ items }: { items: { name: string; value: number }[] }) { return <div className="h-[285px]">{items.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={items} layout="vertical" margin={{ top: 8, right: 24, left: 8, bottom: 8 }}><CartesianGrid stroke="#f0eff5" horizontal={false} /><XAxis type="number" tickLine={false} axisLine={false} tick={{ fill: '#9ca3b4', fontSize: 10 }} /><YAxis type="category" dataKey="name" width={100} tickLine={false} axisLine={false} tick={{ fill: '#687084', fontSize: 10 }} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="value" name="Opportunities" fill="#7164d2" radius={[0, 6, 6, 0]} barSize={19} /></BarChart></ResponsiveContainer> : <ChartEmpty />}</div> }
function percent(value: number, total: number) { return total ? Math.round(value / total * 100) : 0 }
function humanize(value: string) { return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, character => character.toUpperCase()) }

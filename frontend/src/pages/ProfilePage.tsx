import { useEffect, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BriefcaseBusiness, Check, ExternalLink, Plus, Save, Search, Sparkles, Trash2, UserRound } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { zodResolver } from '@hookform/resolvers/zod'
import { useAuth } from '../auth'
import { apiGet, apiWrite, type CareerProfile, type CategoryCatalogItem, type SkillCatalogItem, type UserSkill } from '../api'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'

const profileSchema = z.object({
  fullName: z.string().trim().min(1, 'Enter your name.').max(200),
  experienceLevel: z.string(),
  preferredLocation: z.string().max(200),
  educationLevel: z.string().max(200),
  aboutMe: z.string().max(2000),
  linkedInUrl: z.string().refine(value => !value || /^https?:\/\//i.test(value), 'Enter a valid http or https URL.'),
  portfolioUrl: z.string().refine(value => !value || /^https?:\/\//i.test(value), 'Enter a valid http or https URL.'),
  careerInterests: z.string(),
  targetRoles: z.string(),
})
type ProfileForm = z.infer<typeof profileSchema>
const emptyForm: ProfileForm = { fullName: '', experienceLevel: '', preferredLocation: '', educationLevel: '', aboutMe: '', linkedInUrl: '', portfolioUrl: '', careerInterests: '', targetRoles: '' }
const workModes = [['on_site', 'On-site'], ['hybrid', 'Hybrid'], ['remote', 'Remote']]
const employmentTypes = [['full_time', 'Full time'], ['part_time', 'Part time'], ['contract', 'Contract'], ['freelance', 'Freelance']]
const opportunityTypes = [['job', 'Jobs'], ['internship', 'Internships'], ['graduate_program', 'Graduate programs'], ['training', 'Training']]

export function ProfilePage() {
  const { session, signOut } = useAuth()
  const navigate = useNavigate()
  const token = session?.access_token ?? ''
  const queryClient = useQueryClient()
  const [selectedModes, setSelectedModes] = useState<string[]>([])
  const [selectedEmployment, setSelectedEmployment] = useState<string[]>([])
  const [selectedTypes, setSelectedTypes] = useState<string[]>([])
  const [selectedCategories, setSelectedCategories] = useState<string[]>([])
  const [skillSearch, setSkillSearch] = useState('')
  const [skillLevel, setSkillLevel] = useState('intermediate')
  const [feedback, setFeedback] = useState('')
  const profile = useQuery({ queryKey: ['career-profile'], queryFn: ({ signal }) => apiGet<CareerProfile>('users/me/profile', token, signal), enabled: !!token })
  const skills = useQuery({ queryKey: ['profile-skills'], queryFn: ({ signal }) => apiGet<UserSkill[]>('users/me/skills', token, signal), enabled: !!token })
  const categoryCatalog = useQuery({ queryKey: ['category-catalog'], queryFn: ({ signal }) => apiGet<CategoryCatalogItem[]>('categories?limit=50', token, signal), enabled: !!token, staleTime: 5 * 60_000 })
  const catalog = useQuery({
    queryKey: ['skill-catalog', skillSearch.trim()],
    queryFn: ({ signal }) => apiGet<SkillCatalogItem[]>(`skills?limit=12${skillSearch.trim() ? `&q=${encodeURIComponent(skillSearch.trim())}` : ''}`, token, signal),
    enabled: !!token && skillSearch.trim().length > 0,
  })
  const form = useForm<ProfileForm>({ resolver: zodResolver(profileSchema), defaultValues: emptyForm })
  const resetForm = form.reset

  useEffect(() => {
    if (!profile.data) return
    resetForm({
      fullName: profile.data.full_name ?? '',
      experienceLevel: profile.data.experience_level ?? '',
      preferredLocation: profile.data.preferred_location ?? '',
      educationLevel: profile.data.education_level ?? '',
      aboutMe: profile.data.about_me ?? '',
      linkedInUrl: profile.data.linkedin_url ?? '',
      portfolioUrl: profile.data.portfolio_url ?? '',
      careerInterests: (profile.data.career_interests ?? []).join(', '),
      targetRoles: (profile.data.target_roles ?? []).join(', '),
    })
    setSelectedModes(profile.data.preferred_work_modes ?? [])
    setSelectedEmployment(profile.data.preferred_employment_types ?? [])
    setSelectedTypes(profile.data.preferred_opportunity_types ?? [])
    setSelectedCategories(profile.data.preferred_category_keys ?? [])
  }, [profile.data, resetForm])

  const saveProfile = useMutation({
    mutationFn: (values: ProfileForm) => apiWrite<CareerProfile>('users/me/profile', token, 'PATCH', {
      full_name: values.fullName.trim(),
      experience_level: values.experienceLevel || null,
      preferred_location: values.preferredLocation.trim() || null,
      education_level: values.educationLevel.trim() || null,
      about_me: values.aboutMe.trim() || null,
      linkedin_url: values.linkedInUrl.trim() || null,
      portfolio_url: values.portfolioUrl.trim() || null,
      preferred_work_modes: selectedModes,
      preferred_employment_types: selectedEmployment,
      preferred_opportunity_types: selectedTypes,
      preferred_category_keys: selectedCategories,
      career_interests: splitTags(values.careerInterests),
      target_roles: splitTags(values.targetRoles),
    }),
    onSuccess: async data => {
      queryClient.setQueryData(['career-profile'], data)
      await queryClient.invalidateQueries({ queryKey: ['recommendations'] })
      setFeedback('Profile saved. Your recommendations will use these preferences.')
    },
    onError: error => setFeedback(error.message),
  })

  const addSkill = useMutation({
    mutationFn: (skill: SkillCatalogItem) => apiWrite<UserSkill>('users/me/skills', token, 'POST', { skill_key_or_name: skill.skill_key, proficiency_level: skillLevel }),
    onSuccess: async () => {
      setSkillSearch('')
      setFeedback('Skill added to your profile.')
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['profile-skills'] }), queryClient.invalidateQueries({ queryKey: ['career-profile'] }), queryClient.invalidateQueries({ queryKey: ['recommendations'] })])
    },
    onError: error => setFeedback(error.message),
  })
  const removeSkill = useMutation({
    mutationFn: (skillKey: string) => apiWrite(`users/me/skills/${encodeURIComponent(skillKey)}`, token, 'DELETE'),
    onSuccess: async () => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['profile-skills'] }), queryClient.invalidateQueries({ queryKey: ['career-profile'] }), queryClient.invalidateQueries({ queryKey: ['recommendations'] })])
      setFeedback('Skill removed.')
    },
    onError: error => setFeedback(error.message),
  })

  return <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
    <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/90 backdrop-blur-xl"><div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between px-5 sm:px-8"><Link to="/app" className="flex items-center gap-2.5 font-display text-[17px] font-extrabold tracking-[-.6px] text-slate-900"><span className="grid size-9 place-items-center rounded-xl bg-primary text-white"><Sparkles size={19} /></span>MATCH<span className="-ml-2 text-primary">POINT</span></Link><nav className="hidden items-center gap-1 sm:flex"><Link to="/app" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Explore</Link><Link to="/app/recommendations" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">For you</Link><Link to="/app/saved" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Saved</Link><Link to="/app/profile" className="rounded-lg bg-primary/8 px-4 py-2.5 text-xs font-semibold text-primary">Profile</Link><Link to="/app/insights" className="rounded-lg px-4 py-2.5 text-xs font-medium text-slate-500 hover:bg-slate-50 hover:text-primary">Insights</Link></nav><div className="flex items-center gap-3"><div className="hidden text-right sm:block"><p className="text-xs font-semibold text-slate-700">{session?.user.full_name}</p><p className="mt-0.5 text-[10px] text-slate-400">Career explorer</p></div><button onClick={async () => { await signOut(); navigate('/auth', { replace: true }) }} className="text-[11px] font-semibold text-slate-400 hover:text-slate-700">Sign out</button></div></div></header>
    <main className="mx-auto max-w-[1060px] px-5 pb-16 pt-9 sm:px-8 sm:pt-12">
      <div className="mb-8"><div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary"><UserRound size={13} />YOUR CAREER PROFILE</div><h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">Make your next move <span className="text-primary">personal.</span></h1><p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">Tell MATCHPOINT what you do and what you’re looking for to get more relevant recommendations.</p></div>
      {profile.isLoading ? <div className="h-72 animate-pulse rounded-2xl bg-white" /> : profile.isError ? <div className="rounded-2xl border border-rose-100 bg-white p-6 text-sm text-rose-700">{profile.error.message}<button onClick={() => profile.refetch()} className="ml-3 font-semibold text-primary">Try again</button></div> : <form onSubmit={form.handleSubmit(values => saveProfile.mutate(values))} className="space-y-5">
        <section className="rounded-2xl border border-white bg-white p-5 shadow-sm sm:p-7"><SectionHeading icon={<UserRound size={16} />} title="About you" subtitle="Help employers and matching understand your background." /><div className="mt-5 grid gap-4 sm:grid-cols-2">
          <Field label="Full name" error={form.formState.errors.fullName?.message}><Input {...form.register('fullName')} placeholder="Your name" /></Field>
          <Field label="Experience level"><select {...form.register('experienceLevel')} className={selectClass}><option value="">Choose experience level</option>{['entry_level', 'junior', 'mid_level', 'senior', 'lead', 'manager', 'executive'].map(value => <option key={value} value={value}>{humanize(value)}</option>)}</select></Field>
          <Field label="Preferred location" error={form.formState.errors.preferredLocation?.message}><Input {...form.register('preferredLocation')} placeholder="City, country, or remote" /></Field>
          <Field label="Education"><Input {...form.register('educationLevel')} placeholder="Degree or education level" /></Field>
          <div className="sm:col-span-2"><Field label="About me" error={form.formState.errors.aboutMe?.message}><textarea {...form.register('aboutMe')} rows={4} placeholder="A short introduction about your experience and goals…" className="w-full resize-y rounded-xl border border-input bg-white px-4 py-3 text-sm outline-none transition placeholder:text-slate-400 focus:border-primary/45 focus:ring-4 focus:ring-ring/10" /></Field></div>
          <Field label="LinkedIn profile" error={form.formState.errors.linkedInUrl?.message}><div className="relative"><ExternalLink className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={14} /><Input {...form.register('linkedInUrl')} className="pl-10" placeholder="https://linkedin.com/in/you" /></div></Field>
          <Field label="Portfolio or website" error={form.formState.errors.portfolioUrl?.message}><div className="relative"><ExternalLink className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={14} /><Input {...form.register('portfolioUrl')} className="pl-10" placeholder="https://your-site.com" /></div></Field>
        </div></section>

        <section className="rounded-2xl border border-white bg-white p-5 shadow-sm sm:p-7"><SectionHeading icon={<BriefcaseBusiness size={16} />} title="What you’re looking for" subtitle="Choose the types of opportunities that fit your goals." /><div className="mt-5 space-y-5"><ChoiceGroup label="Work mode" options={workModes} selected={selectedModes} onChange={setSelectedModes} /><ChoiceGroup label="Employment type" options={employmentTypes} selected={selectedEmployment} onChange={setSelectedEmployment} /><ChoiceGroup label="Opportunity type" options={opportunityTypes} selected={selectedTypes} onChange={setSelectedTypes} /><fieldset><legend className="mb-2 text-[10px] font-semibold text-slate-600">Career categories</legend>{categoryCatalog.isLoading ? <p className="text-[10px] text-slate-400">Loading categories…</p> : <div className="flex flex-wrap gap-2">{(categoryCatalog.data ?? []).map(item => { const active = selectedCategories.includes(item.category_key); return <button type="button" key={item.category_key} onClick={() => setSelectedCategories(current => active ? current.filter(key => key !== item.category_key) : [...current, item.category_key])} className={`rounded-full border px-3 py-2 text-[10px] font-semibold transition ${active ? 'border-primary/25 bg-primary/8 text-primary' : 'border-slate-200 bg-white text-slate-500 hover:border-primary/20'}`}>{active && <Check size={11} className="mr-1 inline" />}{item.category_name}</button> })}{categoryCatalog.data?.length === 0 && <p className="text-[10px] text-slate-400">No categories are available right now.</p>}</div>}</fieldset><div className="grid gap-4 sm:grid-cols-2"><Field label="Career interests" hint="Separate multiple interests with commas"><Input {...form.register('careerInterests')} placeholder="Product design, data analytics" /></Field><Field label="Target roles" hint="Separate roles with commas"><Input {...form.register('targetRoles')} placeholder="Product designer, UX researcher" /></Field></div></div></section>

        <section className="rounded-2xl border border-white bg-white p-5 shadow-sm sm:p-7"><SectionHeading icon={<Sparkles size={16} />} title="Your skills" subtitle="Add skills to improve the accuracy of your matches." /><div className="mt-5 grid gap-3 sm:grid-cols-[1fr_170px_auto] sm:items-end"><Field label="Find a skill"><div className="relative"><Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" /><Input value={skillSearch} onChange={event => setSkillSearch(event.target.value)} className="pl-10" placeholder="Search skills…" /></div></Field><Field label="Proficiency"><select value={skillLevel} onChange={event => setSkillLevel(event.target.value)} className={selectClass}>{['beginner', 'intermediate', 'advanced', 'expert'].map(level => <option key={level} value={level}>{humanize(level)}</option>)}</select></Field><span className="hidden sm:block" />
          </div>
          {skillSearch.trim() && <div className="mt-2 overflow-hidden rounded-xl border border-slate-100">{catalog.isLoading ? <p className="p-3 text-xs text-slate-400">Searching…</p> : catalog.data?.length ? catalog.data.map(skill => { const alreadyAdded = (skills.data ?? []).some(item => item.skill_key === skill.skill_key); return <div key={skill.skill_key} className="flex items-center justify-between border-b border-slate-50 px-3 py-2.5 last:border-0"><span><strong className="block text-xs font-semibold text-slate-700">{skill.skill_name}</strong><small className="text-[10px] text-slate-400">{skill.skill_group || `${skill.active_opportunity_count} active opportunities`}</small></span><button type="button" onClick={() => addSkill.mutate(skill)} disabled={alreadyAdded || addSkill.isPending} className="inline-flex items-center gap-1 rounded-lg bg-primary/8 px-3 py-2 text-[10px] font-semibold text-primary disabled:opacity-50">{alreadyAdded ? <><Check size={12} />Added</> : <><Plus size={12} />Add</>}</button></div> }) : <p className="p-3 text-xs text-slate-400">No matching skills found.</p>}</div>}
          <div className="mt-4 flex flex-wrap gap-2">{(skills.data ?? []).map(skill => <span key={skill.skill_key} className="inline-flex items-center gap-2 rounded-full border border-primary/10 bg-primary/[.04] py-1 pl-3 pr-1.5 text-[10px] font-semibold text-slate-700"><span>{skill.skill_name}<small className="ml-1.5 font-normal text-slate-400">{skill.proficiency_level || 'level not set'}</small></span><button type="button" aria-label={`Remove ${skill.skill_name}`} onClick={() => removeSkill.mutate(skill.skill_key)} className="grid size-6 place-items-center rounded-full text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={12} /></button></span>)}</div>
        </section>

        <div className="sticky bottom-3 z-10 flex flex-col items-start justify-between gap-3 rounded-2xl border border-white/80 bg-white/95 p-3 shadow-lg backdrop-blur sm:flex-row sm:items-center sm:px-5"><div className="text-[10px] text-slate-500">{feedback || 'Your profile preferences shape your recommendations.'}</div><div className="flex w-full gap-2 sm:w-auto"><Link to="/app/recommendations" className="inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-200 px-4 text-[11px] font-semibold text-slate-600 hover:border-primary/20 hover:text-primary sm:flex-none">See matches<ArrowRight size={13} /></Link><Button type="submit" disabled={saveProfile.isPending} className="h-10 flex-1 px-5 sm:flex-none"><Save size={14} />{saveProfile.isPending ? 'Saving…' : 'Save profile'}</Button></div></div>
      </form>}
    </main>
  </div>
}

function SectionHeading({ icon, title, subtitle }: { icon: ReactNode; title: string; subtitle: string }) { return <div className="flex items-start gap-3"><span className="grid size-9 place-items-center rounded-xl bg-primary/8 text-primary">{icon}</span><span><strong className="block text-sm font-bold text-slate-800">{title}</strong><small className="mt-1 block text-[10px] leading-4 text-slate-400">{subtitle}</small></span></div> }
function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: ReactNode }) { return <label className="block"><span className="mb-1.5 flex items-center justify-between text-[10px] font-semibold text-slate-600"><span>{label}</span>{hint && <small className="font-normal text-slate-400">{hint}</small>}</span>{children}{error && <small className="mt-1 block text-[10px] text-rose-600">{error}</small>}</label> }
function ChoiceGroup({ label, options, selected, onChange }: { label: string; options: string[][]; selected: string[]; onChange: (values: string[]) => void }) { return <fieldset><legend className="mb-2 text-[10px] font-semibold text-slate-600">{label}</legend><div className="flex flex-wrap gap-2">{options.map(([value, labelText]) => { const active = selected.includes(value); return <button type="button" key={value} onClick={() => onChange(active ? selected.filter(item => item !== value) : [...selected, value])} className={`rounded-full border px-3.5 py-2 text-[10px] font-semibold transition ${active ? 'border-primary/25 bg-primary/8 text-primary' : 'border-slate-200 bg-white text-slate-500 hover:border-primary/20'}`}>{active && <Check size={11} className="mr-1 inline" />}{labelText}</button> })}</div></fieldset> }
const selectClass = 'h-12 w-full rounded-xl border border-input bg-white px-4 text-sm text-slate-700 outline-none focus:border-primary/45 focus:ring-4 focus:ring-ring/10'
function splitTags(value: string) { return [...new Set(value.split(',').map(item => item.trim()).filter(Boolean))] }
function humanize(value: string) { return value.replace(/[_-]+/g, ' ').replace(/\b\w/g, character => character.toUpperCase()) }

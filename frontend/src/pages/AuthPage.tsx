import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowDown, ArrowRight, ArrowUpRight, BriefcaseBusiness, Check, ChevronDown, Eye, EyeOff, LockKeyhole, Mail, MapPin, Search, Sparkles, Target, X } from 'lucide-react'
import { useAuth } from '../auth'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'

const loginSchema = z.object({
  email: z.string().trim().min(1, 'Enter your email address.').email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})
const registerSchema = z.object({
  fullName: z.string().trim().min(1, 'Enter your full name.').max(200, 'Name must be 200 characters or fewer.'),
  email: z.string().trim().min(1, 'Enter your email address.').email('Enter a valid email address.').max(256),
  password: z.string().min(8, 'Use at least 8 characters.').regex(/[A-Z]/, 'Add at least one uppercase letter.').regex(/[a-z]/, 'Add at least one lowercase letter.').regex(/[0-9]/, 'Add at least one number.'),
})
type LoginValues = z.infer<typeof loginSchema>
type RegisterValues = z.infer<typeof registerSchema>
type ApiError = Error & { details?: Record<string, string[]> }
type Job = { company: string; initials: string; tone: string; title: string; location: string; meta: string; match: number }

const jobs: Job[] = [
  { company: 'Nile Technologies', initials: 'N', tone: 'mint', title: 'Product Designer', location: 'Cairo, Egypt', meta: 'Full time · Hybrid', match: 96 },
  { company: 'Breadfast', initials: 'B', tone: 'peach', title: 'Senior UX Researcher', location: 'Cairo, Egypt', meta: 'Full time · On-site', match: 89 },
  { company: 'RemotePass', initials: 'R', tone: 'lilac', title: 'Product Designer', location: 'Remote · Egypt', meta: 'Full time · Remote', match: 84 },
]

export function AuthPage() {
  const [mode, setMode] = useState<'login' | 'register'>(() => window.location.pathname.endsWith('/register') ? 'register' : 'login')
  const [showPassword, setShowPassword] = useState(false)
  const [remember, setRemember] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const location = useLocation()
  const { signIn, register } = useAuth()
  const [submitting, setSubmitting] = useState(false)
  const loginForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: '', password: '' } })
  const registerForm = useForm<RegisterValues>({ resolver: zodResolver(registerSchema), defaultValues: { fullName: '', email: '', password: '' } })
  const emailError = mode === 'login' ? loginForm.formState.errors.email?.message : registerForm.formState.errors.email?.message
  const passwordError = mode === 'login' ? loginForm.formState.errors.password?.message : registerForm.formState.errors.password?.message
  const activeForm = mode === 'login' ? loginForm : registerForm
  const busy = submitting || activeForm.formState.isSubmitting

  useEffect(() => {
    setMode(location.pathname.endsWith('/register') ? 'register' : 'login')
  }, [location.pathname])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    const submitHandler = mode === 'login'
      ? loginForm.handleSubmit(async values => {
          try {
            await signIn(values.email, values.password, remember)
            navigate(location.state?.from?.pathname ?? '/app', { replace: true })
          } catch (exception) { applyApiError(exception as ApiError) }
        })
      : registerForm.handleSubmit(async values => {
          try {
            await register(values.email, values.password, values.fullName)
            navigate(location.state?.from?.pathname ?? '/app', { replace: true })
          } catch (exception) { applyApiError(exception as ApiError) }
        })
    try { await submitHandler(event) } finally { setSubmitting(false) }
  }

  function applyApiError(exception: ApiError) {
    setError(exception.message)
    const details = exception.details
    if (!details) return
    for (const [key, messages] of Object.entries(details)) {
      const name = key.toLowerCase() === 'fullname' ? 'fullName' : key.toLowerCase()
      if (name === 'email' || name === 'password') activeForm.setError(name, { message: messages[0] })
      else if (name === 'fullName' && mode === 'register') registerForm.setError('fullName', { message: messages[0] })
    }
  }

  function changeMode(next: 'login' | 'register') {
    setMode(next)
    setError('')
    navigate(next === 'login' ? '/auth' : '/auth/register', { replace: true, state: location.state })
  }

  return (
    <main className="grid min-h-screen overflow-hidden bg-background lg:grid-cols-[minmax(560px,46%)_1fr]">
      <section className="relative z-10 flex min-h-screen flex-col bg-background px-6 sm:px-10 xl:px-[clamp(3rem,8vw,8.5rem)]">
        <header className="mx-auto flex w-full max-w-[520px] items-center justify-between py-7 sm:py-9">
          <Link to="/auth" className="flex items-center gap-2.5 font-display text-[18px] font-extrabold tracking-[-.7px] text-slate-900"><span className="grid size-9 place-items-center rounded-xl bg-primary text-white shadow-lg shadow-primary/20"><Target size={20} strokeWidth={2.4} /></span>MATCH<span className="-ml-2 text-primary">POINT</span></Link>
          <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex"><span>{mode === 'login' ? 'New around here?' : 'Already have an account?'}</span><button className="inline-flex items-center gap-1 font-semibold text-primary hover:text-primary/75" onClick={() => changeMode(mode === 'login' ? 'register' : 'login')}>{mode === 'login' ? 'Create an account' : 'Sign in'}<ArrowUpRight size={13} /></button></div>
        </header>

        <div className="mx-auto flex w-full max-w-[420px] flex-1 flex-col justify-center pb-8 pt-6 sm:pt-0">
          <div className="mb-7 inline-flex w-fit items-center gap-1.5 rounded-full border border-primary/10 bg-white/70 px-3 py-1.5 text-[9px] font-bold tracking-[1.2px] text-primary shadow-sm"><Sparkles size={12} /> YOUR CAREER, IN FOCUS</div>
          <h1 className="mb-3 font-display text-[42px] font-extrabold leading-[1.1] tracking-[-2px] text-slate-900 sm:text-[48px]">{mode === 'login' ? <>Find work that<br /><span className="text-primary">fits you.</span></> : <>Make your next<br /><span className="text-primary">move count.</span></>}</h1>
          <p className="mb-8 max-w-[370px] text-[14px] leading-6 text-slate-500">{mode === 'login' ? 'Sign in to discover opportunities picked for your skills, goals, and the way you want to work.' : 'Create your account and get a clearer view of opportunities built around your ambitions.'}</p>

          <div className="rounded-[22px] border border-white bg-white p-6 shadow-card sm:p-7">
            <div className="mb-6 flex items-start justify-between"><div><h2 className="font-display text-[20px] font-bold tracking-[-.5px] text-slate-900">{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2><p className="mt-1 text-[12px] text-slate-500">{mode === 'login' ? 'Enter your details to access your account.' : 'A few details to get your journey started.'}</p></div><span className="grid size-9 place-items-center rounded-xl bg-secondary text-primary"><LockKeyhole size={16} /></span></div>
            <form onSubmit={submit} noValidate className="space-y-4">
              {mode === 'register' && <div className="space-y-1.5"><Label htmlFor="fullName">Full name</Label><div className="relative"><span className="pointer-events-none absolute left-3.5 top-1/2 grid size-5 -translate-y-1/2 place-items-center rounded-full bg-primary/10 text-[10px] font-bold text-primary">✳</span><Input id="fullName" autoComplete="name" placeholder="Your full name" aria-invalid={!!registerForm.formState.errors.fullName} className="pl-11" {...registerForm.register('fullName')} /></div>{registerForm.formState.errors.fullName && <p className="text-xs text-destructive">{registerForm.formState.errors.fullName.message}</p>}</div>}
              <div className="space-y-1.5"><Label htmlFor="email">Email address</Label><div className="relative"><Mail className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={16} /><Input id="email" type="email" autoComplete="email" placeholder="you@example.com" aria-invalid={!!emailError} className="pl-10" {...(mode === 'login' ? loginForm.register('email') : registerForm.register('email'))} /></div>{emailError && <p className="text-xs text-destructive">{emailError}</p>}</div>
              <div className="space-y-1.5"><Label htmlFor="password">Password</Label><div className="relative"><LockKeyhole className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={16} /><Input id="password" type={showPassword ? 'text' : 'password'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder={mode === 'login' ? 'Enter your password' : 'At least 8 characters'} aria-invalid={!!passwordError} className="pl-10 pr-11" {...(mode === 'login' ? loginForm.register('password') : registerForm.register('password'))} /><button type="button" onClick={() => setShowPassword(!showPassword)} aria-label={showPassword ? 'Hide password' : 'Show password'} className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 transition hover:text-slate-700">{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div>{passwordError && <p className="text-xs text-destructive">{passwordError}</p>}</div>

              {mode === 'login' ? <div className="flex items-center justify-between pt-0.5"><label className="group flex cursor-pointer items-center gap-2 text-[11px] text-slate-500"><input type="checkbox" className="peer sr-only" checked={remember} onChange={event => setRemember(event.target.checked)} /><span className="grid size-[15px] place-items-center rounded border border-slate-300 bg-white text-transparent transition peer-checked:border-primary peer-checked:bg-primary peer-checked:text-white"><Check size={11} /></span>Keep me signed in</label><button type="button" className="text-[11px] font-semibold text-primary hover:text-primary/70" onClick={() => setError('Password reset is not available yet. Please contact support for help.')}>Forgot password?</button></div> : <p className="flex items-center gap-2 text-[10px] leading-4 text-slate-400"><span className="size-1.5 rounded-full bg-emerald-400" />8+ characters, uppercase, lowercase, and a number.</p>}

              {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-red-100 bg-red-50 px-3 py-2.5 text-xs leading-5 text-red-700"><span className="grid size-4 shrink-0 place-items-center rounded-full bg-red-100 font-bold">!</span><span className="flex-1">{error}</span><button type="button" onClick={() => setError('')} aria-label="Dismiss"><X size={14} /></button></div>}
              <Button type="submit" disabled={busy} className="w-full">{busy ? <><span className="size-4 animate-spin rounded-full border-2 border-white/35 border-t-white" />{mode === 'login' ? 'Signing in…' : 'Creating account…'}</> : <>{mode === 'login' ? 'Sign in to MATCHPOINT' : 'Create my account'}<ArrowRight size={17} /></>}</Button>
              <div className="flex items-center justify-center gap-1.5 pt-0.5 text-[10px] text-slate-400"><LockKeyhole size={11} />Your information is encrypted and secure</div>
            </form>
            <div className="mt-5 border-t border-slate-100 pt-4 text-center text-[11px] text-slate-500 sm:hidden">{mode === 'login' ? 'New to MATCHPOINT?' : 'Already part of MATCHPOINT?'} <button className="font-semibold text-primary" onClick={() => changeMode(mode === 'login' ? 'register' : 'login')}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></div>
          </div>
          <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 text-[9px] font-medium tracking-[.35px] text-slate-400"><span>© 2025 MATCHPOINT</span><span className="flex items-center gap-2.5"><a className="hover:text-slate-600" href="mailto:support@matchpoint.app">Help &amp; support</a><i className="size-0.5 rounded-full bg-slate-300" /><a className="hover:text-slate-600" href="#privacy">Privacy</a><i className="size-0.5 rounded-full bg-slate-300" /><a className="hover:text-slate-600" href="#terms">Terms</a></span></footer>
        </div>
      </section>

      <aside className="relative hidden min-h-screen overflow-hidden bg-[#eef0fb] px-12 py-9 lg:block xl:px-[clamp(3rem,6vw,6.5rem)]"><div className="pointer-events-none absolute -right-32 -top-32 size-[480px] rounded-full bg-[#dde0f8]/70 blur-2xl" /><div className="pointer-events-none absolute -bottom-52 -left-28 size-[520px] rounded-full bg-[#d9f1e9]/65 blur-3xl" /><div className="pointer-events-none absolute right-[22%] top-[39%] size-[220px] rounded-full bg-[#eadfff]/70 blur-3xl" />
        <header className="relative z-10 flex items-center justify-between text-[9px] font-bold tracking-[1.25px] text-slate-400"><span className="inline-flex items-center gap-2"><i className="size-1.5 rounded-full bg-emerald-400 shadow-[0_0_0_3px_rgba(52,211,153,.15)]" />LIVE MATCHES</span><span className="inline-flex items-center gap-1.5">EGYPT &amp; BEYOND <ChevronDown size={13} /></span></header>
        <div className="relative z-10 mx-auto mt-[clamp(3.5rem,10vh,7.5rem)] max-w-[560px]"><span className="inline-flex items-center gap-1.5 rounded-full border border-white/80 bg-white/65 px-3 py-1.5 text-[9px] font-bold tracking-[.9px] text-primary shadow-sm"><Sparkles size={12} />A BETTER WAY TO FIND YOUR FIT</span><h2 className="mt-5 font-display text-[clamp(2.5rem,4vw,3.7rem)] font-extrabold leading-[1.08] tracking-[-2px] text-slate-900">The right opportunity<br />changes <span className="text-primary">everything.</span></h2><p className="mt-3 text-[13px] text-slate-500">Less scrolling. More possibilities that feel like you.</p>
          <div className="mt-9 space-y-3"><div className="flex items-center justify-between px-1 text-[8px] font-bold tracking-[1px] text-slate-400"><span className="inline-flex items-center gap-1.5"><Search size={12} />OPPORTUNITIES PICKED FOR YOU</span><span className="inline-flex items-center gap-1">VIEW ALL <ArrowUpRight size={11} /></span></div>{jobs.map((job, index) => <JobCard key={job.company} job={job} index={index} />)}</div>
          <div className="mt-6 flex items-center gap-3"><div className="flex -space-x-2"><span className="grid size-7 place-items-center rounded-full border-2 border-[#eef0fb] bg-[#d9eee8] text-[9px] font-bold text-emerald-700">R</span><span className="grid size-7 place-items-center rounded-full border-2 border-[#eef0fb] bg-[#fae6dc] text-[9px] font-bold text-orange-700">M</span><span className="grid size-7 place-items-center rounded-full border-2 border-[#eef0fb] bg-[#e7def6] text-[9px] font-bold text-violet-700">A</span><span className="grid size-7 place-items-center rounded-full border-2 border-[#eef0fb] bg-primary text-[9px] font-bold text-white">+</span></div><span className="flex flex-col"><strong className="text-[10px] text-slate-700">Built around you.</strong><small className="mt-0.5 text-[9px] text-slate-400">Your skills. Your ambitions. Your next chapter.</small></span></div>
        </div><div className="absolute bottom-8 left-1/2 flex -translate-x-1/2 items-center gap-2 text-[8px] font-bold tracking-[1.1px] text-slate-400">SCROLL TO EXPLORE <ArrowDown size={12} /></div>
      </aside>
    </main>
  )
}

function JobCard({ job, index }: { job: Job; index: number }) {
  return <article className={`flex items-center gap-3 rounded-2xl border border-white/90 bg-white/80 p-3.5 shadow-[0_12px_32px_-24px_rgba(37,48,85,.4)] backdrop-blur transition duration-300 hover:-translate-y-0.5 hover:bg-white ${index === 1 ? 'lg:ml-7 lg:mr-[-7px]' : ''}`}><div className={`grid size-10 shrink-0 place-items-center rounded-xl text-sm font-extrabold ${job.tone === 'mint' ? 'bg-[#e4f4ed] text-[#319477]' : job.tone === 'peach' ? 'bg-[#fff0e7] text-[#d58b58]' : 'bg-[#eee8fb] text-[#8566c3]'}`}>{job.initials}</div><div className="min-w-0 flex-1"><strong className="block truncate text-[11px] font-bold text-slate-800">{job.title}</strong><span className="mt-0.5 block text-[9px] text-slate-500">{job.company}</span><span className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[8px] text-slate-400"><span className="inline-flex items-center gap-1"><MapPin size={10} />{job.location}</span><span className="inline-flex items-center gap-1"><BriefcaseBusiness size={10} />{job.meta}</span></span></div><div className="flex min-w-[42px] flex-col items-center rounded-lg bg-[#e8f6ef] px-2 py-1.5"><span className="text-[11px] font-extrabold text-[#27946c]">{job.match}%</span><small className="text-[7px] font-semibold text-[#55a98b]">match</small></div></article>
}

import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { QueryClient } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth'
import { ProtectedRoute } from './components/ProtectedRoute'
import { Button } from './components/ui/button'
import { AuthPage } from './pages/AuthPage'
import './styles.css'

const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: 1, refetchOnWindowFocus: false } } })

function WorkspacePage() {
  const { session, signOut } = useAuth()
  if (!session) return null
  return <main className="grid min-h-screen place-items-center bg-background px-6"><section className="w-full max-w-lg rounded-3xl border border-white bg-white p-8 shadow-card"><span className="grid size-11 place-items-center rounded-2xl bg-primary text-white"><span className="text-lg font-extrabold">{session.user.full_name.charAt(0).toUpperCase()}</span></span><p className="mt-6 text-[10px] font-bold tracking-[1.5px] text-primary">ACCOUNT READY</p><h1 className="mt-2 font-display text-3xl font-extrabold tracking-[-1px] text-slate-900">Welcome, {session.user.full_name.split(' ')[0]}.</h1><p className="mt-3 text-sm leading-6 text-slate-500">Your MATCHPOINT account is connected. Opportunity discovery and profile features will be added here next.</p><div className="mt-6 flex items-center justify-between rounded-2xl bg-secondary/70 p-4"><span className="text-xs text-slate-500">Signed in as</span><strong className="text-xs text-slate-800">{session.user.email}</strong></div><Button className="mt-6 w-full" variant="outline" onClick={async () => { await signOut(); window.location.assign('/auth') }}>Sign out</Button></section></main>
}

function App() {
  return <QueryClientProvider client={queryClient}><AuthProvider><BrowserRouter><Routes><Route path="/" element={<Navigate to="/auth" replace />} /><Route path="/auth" element={<AuthPage />} /><Route path="/auth/register" element={<AuthPage />} /><Route element={<ProtectedRoute />}><Route path="/app" element={<WorkspacePage />} /></Route><Route path="*" element={<Navigate to="/auth" replace />} /></Routes></BrowserRouter></AuthProvider></QueryClientProvider>
}

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)

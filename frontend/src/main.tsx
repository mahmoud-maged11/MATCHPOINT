import React, { Suspense, lazy } from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { QueryClient } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AuthPage } from './pages/AuthPage'
import { OpportunitiesPage } from './pages/OpportunitiesPage'
import { RecommendationsPage } from './pages/RecommendationsPage'
import { SavedOpportunitiesPage } from './pages/SavedOpportunitiesPage'
import { ProfilePage } from './pages/ProfilePage'
const InsightsPage = lazy(() => import('./pages/InsightsPage').then(module => ({ default: module.InsightsPage })))
const DataPulsePage = lazy(() => import('./pages/DataPulsePage').then(module => ({ default: module.DataPulsePage })))
import './styles.css'

const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: 1, refetchOnWindowFocus: false } } })

function App() {
  return <QueryClientProvider client={queryClient}><AuthProvider><BrowserRouter><Routes><Route path="/" element={<Navigate to="/app" replace />} /><Route path="/auth" element={<AuthPage />} /><Route path="/auth/register" element={<AuthPage />} /><Route element={<ProtectedRoute />}><Route path="/app" element={<OpportunitiesPage />} /><Route path="/app/opportunities/:id" element={<OpportunitiesPage />} /><Route path="/app/recommendations" element={<RecommendationsPage />} /><Route path="/app/saved" element={<SavedOpportunitiesPage />} /><Route path="/app/profile" element={<ProfilePage />} /><Route path="/app/insights" element={<Suspense fallback={<div className="grid min-h-screen place-items-center bg-[#f7f8fc] text-sm text-slate-500">Loading insights…</div>}><InsightsPage /></Suspense>} /><Route path="/app/data-pulse" element={<Suspense fallback={<div className="grid min-h-screen place-items-center bg-[#f7f8fc] text-sm text-slate-500">Loading data pulse…</div>}><DataPulsePage /></Suspense>} /></Route><Route path="*" element={<Navigate to="/app" replace />} /></Routes></BrowserRouter></AuthProvider></QueryClientProvider>
}

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>)

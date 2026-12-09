import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BriefcaseBusiness, Bookmark, Check, ExternalLink, MapPin, NotebookPen, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AppHeader } from '../components/AppHeader'
import { useAuth } from '../auth'
import { apiGet, apiWrite, type PagedResult, type SavedOpportunity } from '../api'
import { Button } from '../components/ui/button'

const APPLICATION_STATUSES = [
  { value: 'saved', label: 'Saved' },
  { value: 'applied', label: 'Applied' },
  { value: 'interviewing', label: 'Interviewing' },
  { value: 'offered', label: 'Offered' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
] as const

interface UpdateSavedVariables {
  opportunityId: string
  applicationStatus: string
  notes: string | null
  kind: 'status' | 'notes'
}

export function SavedOpportunitiesPage() {
  const { session } = useAuth()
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

  return (
    <div className="min-h-screen bg-[#f7f8fc] text-slate-800">
      <AppHeader />

      <main className="mx-auto max-w-[1120px] px-5 pb-16 pt-9 sm:px-8 sm:pt-12">
        <div className="mb-8 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <div className="mb-3 flex items-center gap-2 text-[10px] font-bold tracking-[1.15px] text-primary">
              <Bookmark size={13} />
              YOUR SHORTLIST
            </div>
            <h1 className="font-display text-[32px] font-extrabold leading-tight tracking-[-1.4px] text-slate-900 sm:text-[38px]">
              Saved <span className="text-primary">opportunities.</span>
            </h1>
            <p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">
              Keep the roles you’re interested in close, track your application progress, and save private notes.
            </p>
          </div>
          <Link
            to="/app/explore"
            className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-primary px-4 text-xs font-semibold text-white shadow-sm transition hover:bg-primary/90"
          >
            <BriefcaseBusiness size={15} />
            Explore opportunities
          </Link>
        </div>

        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-800">Your saved list</h2>
            <p className="mt-1 text-[10px] text-slate-400">
              {saved.data
                ? `${saved.data.total} ${saved.data.total === 1 ? 'opportunity' : 'opportunities'} saved`
                : 'Loading your shortlist…'}
            </p>
          </div>
        </div>

        {saved.isLoading && (
          <div className="space-y-3">
            {[0, 1, 2].map(item => (
              <div key={item} className="h-28 animate-pulse rounded-2xl bg-white" />
            ))}
          </div>
        )}

        {saved.isError && (
          <div className="rounded-2xl border border-rose-100 bg-white p-6 text-sm text-rose-700">
            {saved.error.message}
            <button onClick={() => saved.refetch()} className="ml-3 font-semibold text-primary">
              Try again
            </button>
          </div>
        )}

        {!saved.isLoading && !saved.isError && saved.data?.items.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-16 text-center">
            <div className="mx-auto grid size-12 place-items-center rounded-2xl bg-secondary text-primary">
              <Bookmark size={20} />
            </div>
            <h3 className="mt-4 text-sm font-bold text-slate-800">Your shortlist is ready</h3>
            <p className="mx-auto mt-1 max-w-sm text-xs leading-5 text-slate-500">
              Save opportunities while browsing and they’ll show up here for easy follow-up.
            </p>
            <Link
              to="/app/explore"
              className="mt-5 inline-flex rounded-lg bg-primary px-4 py-2.5 text-xs font-semibold text-white"
            >
              Find opportunities
            </Link>
          </div>
        )}

        <div className="space-y-3">
          {saved.data?.items.map(item => (
            <SavedOpportunityCard
              key={item.id}
              item={item}
              token={token}
              removing={remove.isPending}
              onRemove={() => remove.mutate(item.opportunity_id)}
            />
          ))}
        </div>

        {saved.data?.has_next_page && (
          <p className="mt-5 text-center text-xs text-slate-400">
            Showing the first 100 saved opportunities.
          </p>
        )}

        {remove.isError && (
          <p role="alert" className="mt-4 text-xs text-rose-600">
            {remove.error.message}
          </p>
        )}
      </main>
    </div>
  )
}

function SavedOpportunityCard({
  item,
  token,
  removing,
  onRemove,
}: {
  item: SavedOpportunity
  token: string
  removing: boolean
  onRemove: () => void
}) {
  const queryClient = useQueryClient()
  const opportunity = item.opportunity

  const [selectedStatus, setSelectedStatus] = useState(item.application_status)
  const [notesOpen, setNotesOpen] = useState(Boolean(item.notes))
  const [notesDraft, setNotesDraft] = useState(item.notes ?? '')
  const [confirmation, setConfirmation] = useState('')
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    setSelectedStatus(item.application_status)
  }, [item.application_status])

  useEffect(() => {
    setNotesDraft(item.notes ?? '')
  }, [item.notes])

  const updateSaved = useMutation({
    mutationFn: ({ opportunityId, applicationStatus, notes }: UpdateSavedVariables) =>
      apiWrite<SavedOpportunity>(`users/me/saved/${opportunityId}`, token, 'PUT', {
        application_status: applicationStatus,
        notes,
      }),
    onSuccess: async (updated, variables) => {
      setErrorMessage('')
      setConfirmation(variables.kind === 'status' ? 'Status updated.' : 'Notes saved.')
      setSelectedStatus(updated.application_status)
      setNotesDraft(updated.notes ?? '')
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['saved-opportunities'] }),
        queryClient.invalidateQueries({ queryKey: ['saved-status', variables.opportunityId] }),
      ])
    },
    onError: error => {
      setConfirmation('')
      setErrorMessage(error instanceof Error ? error.message : 'Could not update saved opportunity.')
    },
  })

  const handleStatusChange = (nextStatus: string) => {
    setSelectedStatus(nextStatus)
    setConfirmation('')
    setErrorMessage('')
    updateSaved.mutate({
      opportunityId: item.opportunity_id,
      applicationStatus: nextStatus,
      notes: item.notes,
      kind: 'status',
    })
  }

  const handleSaveNotes = () => {
    setConfirmation('')
    setErrorMessage('')
    updateSaved.mutate({
      opportunityId: item.opportunity_id,
      applicationStatus: selectedStatus,
      notes: notesDraft,
      kind: 'notes',
    })
  }

  return (
    <article className="rounded-2xl border border-white bg-white p-4 shadow-[0_14px_35px_-30px_rgba(30,41,80,.38)] sm:px-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="grid size-11 shrink-0 place-items-center rounded-[14px] bg-primary/10 font-bold text-primary">
          {(opportunity?.organization || 'M').charAt(0).toUpperCase()}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-bold text-slate-800">
              {opportunity?.title ?? 'Opportunity details unavailable'}
            </h3>
            {item.canonical_id_shifted && (
              <span className="rounded-full bg-amber-50 px-2 py-1 text-[9px] font-semibold text-amber-700">
                Listing updated
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {opportunity?.organization || opportunity?.primary_source_name || 'MATCHPOINT listing'}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[10px] text-slate-400">
            <span className="inline-flex items-center gap-1">
              <MapPin size={12} />
              {opportunity?.location?.display || 'Location not specified'}
            </span>
            <span>Saved {new Date(item.saved_at).toLocaleDateString()}</span>

            <label className="inline-flex items-center gap-1.5 text-slate-500">
              <span className="font-semibold">Status</span>
              <select
                aria-label={`Application status for ${opportunity?.title ?? item.opportunity_id}`}
                value={selectedStatus}
                disabled={updateSaved.isPending}
                onChange={event => handleStatusChange(event.target.value)}
                className="h-7 cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-2 text-[10px] font-semibold text-slate-700 outline-none focus:border-primary/45 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {APPLICATION_STATUSES.map(status => (
                  <option key={status.value} value={status.value}>
                    {status.label}
                  </option>
                ))}
              </select>
            </label>

            <button
              type="button"
              onClick={() => setNotesOpen(current => !current)}
              disabled={updateSaved.isPending}
              className="inline-flex items-center gap-1 font-semibold text-primary hover:underline disabled:opacity-50"
            >
              <NotebookPen size={12} />
              {notesOpen ? 'Hide notes' : item.notes ? 'Edit notes' : 'Add notes'}
            </button>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onRemove}
            disabled={removing || updateSaved.isPending}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-[10px] font-semibold text-slate-500 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
          >
            <Trash2 size={13} />
            Remove
          </button>
          {opportunity && (
            <Link
              to={`/app/opportunities/${item.opportunity_id}`}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-[10px] font-semibold text-white transition hover:bg-primary/90"
            >
              View details
              <ExternalLink size={12} />
            </Link>
          )}
        </div>
      </div>

      {notesOpen && (
        <div className="mt-4 border-t border-slate-100 pt-3.5">
          <label className="block">
            <span className="mb-1.5 flex items-center justify-between text-[10px] font-semibold text-slate-600">
              <span>Application notes</span>
              <span className={notesDraft.length > 2000 ? 'text-rose-600' : 'text-slate-400'}>
                {notesDraft.length}/2000
              </span>
            </span>
            <textarea
              aria-label={`Notes for ${opportunity?.title ?? item.opportunity_id}`}
              value={notesDraft}
              disabled={updateSaved.isPending}
              onChange={event => {
                setNotesDraft(event.target.value)
                setConfirmation('')
              }}
              rows={3}
              placeholder="Add interview dates, contact details, or preparation notes…"
              className="w-full resize-y rounded-xl border border-input bg-white px-3.5 py-2.5 text-xs text-slate-700 outline-none transition placeholder:text-slate-400 focus:border-primary/45 focus:ring-4 focus:ring-ring/10 disabled:opacity-50"
            />
          </label>
          <div className="mt-2.5 flex items-center justify-end gap-2">
            <Button
              type="button"
              size="sm"
              disabled={updateSaved.isPending}
              onClick={handleSaveNotes}
            >
              {updateSaved.isPending ? 'Saving…' : 'Save notes'}
            </Button>
          </div>
        </div>
      )}

      {confirmation && (
        <p role="status" className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
          <Check size={13} />
          {confirmation}
        </p>
      )}

      {errorMessage && (
        <p role="alert" className="mt-2.5 text-[11px] font-semibold text-rose-600">
          {errorMessage}
        </p>
      )}
    </article>
  )
}

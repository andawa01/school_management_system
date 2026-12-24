import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Plus } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useAuth } from '@/features/auth/use-auth'
import { useClassSectionNames, useClassSections } from '@/features/enrollment/lookups'
import { formatDate, todayIsoDate } from '@/lib/format'

import { SessionStatusBadge } from './attendance-badges'
import { isAttendanceReviewer } from './attendance-rules'

type AttendanceSession = components['schemas']['AttendanceSessionResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type SessionStatus = '' | 'OPEN' | 'SUBMITTED' | 'LOCKED'

const sessionSchema = z.object({
  class_section_id: z.string().min(1, 'Choose a class section.'),
  attendance_date: z.string().min(1, 'Choose an attendance date.'),
  notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type SessionValues = z.infer<typeof sessionSchema>

function NewSessionDialog({
  year,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const sectionsQuery = useClassSections()
  const sections = (sectionsQuery.data ?? []).filter((section) => section.is_active)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SessionValues>({
    resolver: zodResolver(sessionSchema),
    defaultValues: {
      class_section_id: '',
      attendance_date: todayIsoDate(),
      notes: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: SessionValues) => {
      const { data } = await api.POST('/api/v1/attendance/sessions', {
        body: {
          class_section_id: values.class_section_id,
          attendance_date: values.attendance_date,
          session_type: 'FULL_DAY',
          notes: values.notes || null,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (session) => {
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
      toast.success('Attendance session opened.')
      onOpenChange(false)
      navigate(`/app/attendance/${session.id}`)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Open an attendance session</DialogTitle>
          <DialogDescription>
            Open a full-day session for one class and date inside {year.name}. You can
            only open attendance for classes you teach. A class can have one session per
            date.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Class section"
            htmlFor="session-class"
            error={errors.class_section_id?.message}
            required
          >
            <Select id="session-class" autoFocus {...register('class_section_id')}>
              <option value="">
                {sectionsQuery.isLoading
                  ? 'Loading classes...'
                  : 'Choose a class section'}
              </option>
              {sections.map((section) => (
                <option key={section.id} value={section.id}>
                  {section.name}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Attendance date"
            htmlFor="session-date"
            error={errors.attendance_date?.message}
            hint={`Dates must fall inside ${year.name} (${formatDate(year.start_date)} to ${formatDate(year.end_date)}).`}
            required
          >
            <Input id="session-date" type="date" {...register('attendance_date')} />
          </FormField>

          <FormField
            label="Notes"
            htmlFor="session-notes"
            error={errors.notes?.message}
          >
            <Textarea id="session-notes" rows={2} {...register('notes')} />
          </FormField>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Open session
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function SessionsTab({ year }: { year: AcademicYear }) {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canMark = user?.permissions.includes('attendance.mark') ?? false
  const canSubmit = user?.permissions.includes('attendance.submit') ?? false
  const canLock = user ? isAttendanceReviewer(user) : false

  const [classId, setClassId] = useState('')
  const [status, setStatus] = useState<SessionStatus>('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)
  const [actionTarget, setActionTarget] = useState<{
    type: 'submit' | 'lock'
    session: AttendanceSession
  } | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const getSectionName = (sectionId: string) =>
    sectionNames.get(sectionId) ?? 'Unknown class'

  const sessionsQuery = useQuery({
    queryKey: [
      'attendance',
      'sessions',
      year.id,
      classId,
      status,
      fromDate,
      toDate,
      search,
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/attendance/sessions', {
        params: {
          query: {
            academic_year_id: year.id,
            class_section_id: classId || undefined,
            status: status || undefined,
            from_date: fromDate || undefined,
            to_date: toDate || undefined,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const sessions = sessionsQuery.data?.items ?? []
  const pageCount = pageCountOf(sessionsQuery.data?.total ?? 0)

  const actionMutation = useMutation({
    mutationFn: async (target: {
      type: 'submit' | 'lock'
      session: AttendanceSession
    }) => {
      const path =
        target.type === 'submit'
          ? '/api/v1/attendance/sessions/{session_id}/submit'
          : '/api/v1/attendance/sessions/{session_id}/lock'
      const { data } = await api.POST(path, {
        params: { path: { session_id: target.session.id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, target) => {
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
      toast.success(
        target.type === 'submit' ? 'Attendance session submitted.' : 'Session locked.',
      )
      setActionTarget(null)
      setActionError(null)
    },
    onError: (error) => {
      setActionError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const hasFilters = classId !== '' || status !== '' || fromDate !== '' || toDate !== ''

  const columns: DataTableColumn<AttendanceSession>[] = [
    {
      key: 'date',
      header: 'Date',
      cell: (session) => (
        <span className="font-medium">{formatDate(session.attendance_date)}</span>
      ),
    },
    {
      key: 'class',
      header: 'Class',
      cell: (session) => getSectionName(session.class_section_id),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (session) => <SessionStatusBadge status={session.status} />,
    },
    {
      key: 'notes',
      header: 'Notes',
      cell: (session) => session.notes ?? '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (session) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/app/attendance/${session.id}`}>
              {session.status === 'OPEN' && canMark ? 'Take attendance' : 'View'}
            </Link>
          </Button>
          {session.status === 'OPEN' && canSubmit ? (
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setActionError(null)
                setActionTarget({ type: 'submit', session })
              }}
            >
              Submit
            </Button>
          ) : null}
          {session.status === 'SUBMITTED' && canLock ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setActionError(null)
                setActionTarget({ type: 'lock', session })
              }}
            >
              Lock
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  const actionSession = actionTarget?.session

  return (
    <Card>
      <CardHeader>
        <CardTitle>Attendance sessions · {year.name}</CardTitle>
        <CardDescription>
          Full-day sessions for each class and date. Teachers see only classes they
          teach.
        </CardDescription>
        {canMark ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New session
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap">
          <Select
            aria-label="Filter by class"
            className="lg:w-60"
            value={classId}
            onChange={(event) => {
              setClassId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All class sections</option>
            {sections.map((section) => (
              <option key={section.id} value={section.id}>
                {sectionNames.get(section.id) ?? section.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by session status"
            className="lg:w-44"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as SessionStatus)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            <option value="OPEN">Open</option>
            <option value="SUBMITTED">Submitted</option>
            <option value="LOCKED">Locked</option>
          </Select>
          <div className="flex items-center gap-2">
            <label htmlFor="sessions-from" className="text-sm text-muted-foreground">
              From
            </label>
            <Input
              id="sessions-from"
              type="date"
              value={fromDate}
              onChange={(event) => {
                setFromDate(event.target.value)
                setPage(1)
              }}
              className="w-40"
            />
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="sessions-to" className="text-sm text-muted-foreground">
              To
            </label>
            <Input
              id="sessions-to"
              type="date"
              value={toDate}
              onChange={(event) => {
                setToDate(event.target.value)
                setPage(1)
              }}
              className="w-40"
            />
          </div>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setClassId('')
                setStatus('')
                setFromDate('')
                setToDate('')
                setSearchInput('')
                setSearch('')
                setPage(1)
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by class code or name"
          ariaLabel="Search attendance sessions"
        />

        <DataTable
          columns={columns}
          rows={sessions}
          getRowId={(session) => session.id}
          isLoading={sessionsQuery.isLoading || sectionsQuery.isLoading}
          error={sessionsQuery.error ? getErrorMessage(sessionsQuery.error) : null}
          emptyMessage={
            hasFilters || search
              ? 'No sessions match these filters.'
              : 'No attendance sessions yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {createOpen ? (
        <NewSessionDialog
          year={year}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={actionTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setActionTarget(null)
            setActionError(null)
          }
        }}
        title={actionTarget?.type === 'submit' ? 'Submit attendance' : 'Lock session'}
        description={
          actionSession
            ? actionTarget?.type === 'submit'
              ? `Submit attendance for ${getSectionName(actionSession.class_section_id)} on ${formatDate(actionSession.attendance_date)}? Direct edits stop after submission. Use correction requests for later changes.`
              : `Lock attendance for ${getSectionName(actionSession.class_section_id)} on ${formatDate(actionSession.attendance_date)}? No edits or corrections are allowed after locking.`
            : ''
        }
        confirmLabel={actionTarget?.type === 'submit' ? 'Submit' : 'Lock session'}
        onConfirm={() => {
          if (actionTarget) {
            actionMutation.mutate(actionTarget)
          }
        }}
        isPending={actionMutation.isPending}
        error={actionError}
      />
    </Card>
  )
}

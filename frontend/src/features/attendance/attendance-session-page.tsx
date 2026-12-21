import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { DetailItem, DetailList } from '@/components/detail-list'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useAuth } from '@/features/auth/use-auth'
import { useClassSectionNames } from '@/features/enrollment/lookups'
import { formatDate, formatDateTime } from '@/lib/format'

import { AttendanceEntryGrid, type AttendanceRow } from './attendance-entry-grid'
import { AttendanceStatusBadge, SessionStatusBadge } from './attendance-badges'
import { formatTimeValue, isAttendanceReviewer } from './attendance-rules'
import { CorrectionRequestDialog } from './correction-request-dialog'

type AttendanceRecord = components['schemas']['AttendanceRecordResponse']

export function AttendanceSessionPage() {
  const { sessionId } = useParams()
  const id = sessionId ?? ''
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canMark = user?.permissions.includes('attendance.mark') ?? false
  const canSubmit = user?.permissions.includes('attendance.submit') ?? false
  const canRequest = user?.permissions.includes('attendance.correct.request') ?? false
  const reviewer = user ? isAttendanceReviewer(user) : false

  const [actionOpen, setActionOpen] = useState<'submit' | 'lock' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [correctionRecord, setCorrectionRecord] = useState<{
    record: AttendanceRecord
    studentName: string
  } | null>(null)

  const sessionQuery = useQuery({
    queryKey: ['attendance', 'session', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/attendance/sessions/{session_id}', {
        params: { path: { session_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(id),
  })
  const session = sessionQuery.data

  const recordsQuery = useQuery({
    queryKey: ['attendance', 'session', id, 'records'],
    queryFn: async () => {
      const { data } = await api.GET(
        '/api/v1/attendance/sessions/{session_id}/records',
        { params: { path: { session_id: id } } },
      )
      return data ?? []
    },
    enabled: Boolean(session),
  })
  const records = recordsQuery.data ?? []

  const correctionsQuery = useQuery({
    queryKey: ['attendance', 'session', id, 'corrections'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/attendance/corrections', {
        params: { query: { session_id: id } },
      })
      return data ?? []
    },
    enabled: Boolean(session) && canRequest,
  })

  const isOpen = session?.status === 'OPEN'
  const rosterQuery = useQuery({
    queryKey: [
      'attendance',
      'session',
      id,
      'roster',
      session?.class_section_id,
      session?.academic_year_id,
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/class-sections/{section_id}/roster', {
        params: {
          path: { section_id: session?.class_section_id ?? '' },
          query: { academic_year_id: session?.academic_year_id ?? '' },
        },
      })
      return data ?? []
    },
    enabled: Boolean(session) && isOpen && canMark,
  })
  const roster = rosterQuery.data ?? []

  const { names: sectionNames } = useClassSectionNames()

  const actionMutation = useMutation({
    mutationFn: async (type: 'submit' | 'lock') => {
      const path =
        type === 'submit'
          ? '/api/v1/attendance/sessions/{session_id}/submit'
          : '/api/v1/attendance/sessions/{session_id}/lock'
      const { data } = await api.POST(path, {
        params: { path: { session_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, type) => {
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
      toast.success(
        type === 'submit' ? 'Attendance session submitted.' : 'Session locked.',
      )
      setActionOpen(null)
      setActionError(null)
    },
    onError: (error) => {
      setActionError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/attendance">
        <ArrowLeft aria-hidden="true" />
        Back to attendance
      </Link>
    </Button>
  )

  if (sessionQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Attendance session" description="Loading session..." />
      </div>
    )
  }

  if (sessionQuery.error || !session) {
    return (
      <div className="space-y-6">
        <PageHeader title="Attendance session" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the attendance session</AlertTitle>
          <AlertDescription>
            {sessionQuery.error
              ? getErrorMessage(sessionQuery.error)
              : 'The session does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const className = sectionNames.get(session.class_section_id) ?? 'Class'

  const rows: AttendanceRow[] = []
  const seen = new Set<string>()
  for (const entry of roster) {
    seen.add(entry.student_id)
    rows.push({
      student_id: entry.student_id,
      admission_number: entry.admission_number,
      first_name: entry.first_name,
      last_name: entry.last_name,
      record: records.find((record) => record.student_id === entry.student_id),
    })
  }
  for (const record of records) {
    if (!seen.has(record.student_id)) {
      rows.push({
        student_id: record.student_id,
        admission_number: record.admission_number,
        first_name: record.first_name,
        last_name: record.last_name,
        record,
      })
    }
  }

  const pendingRecordIds = new Set(
    (correctionsQuery.data ?? [])
      .filter((correction) => correction.review_status === 'PENDING')
      .map((correction) => correction.attendance_record_id),
  )

  const columns: DataTableColumn<AttendanceRecord>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (record) => (
        <span className="font-medium">
          {record.first_name} {record.last_name}
        </span>
      ),
    },
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (record) => record.admission_number,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (record) => <AttendanceStatusBadge status={record.status} />,
    },
    {
      key: 'arrival',
      header: 'Arrival time',
      cell: (record) => formatTimeValue(record.arrival_time) || '—',
    },
    {
      key: 'remarks',
      header: 'Remarks',
      cell: (record) => record.remarks ?? '—',
    },
  ]

  const canRequestCorrection = session.status === 'SUBMITTED' && canRequest

  if (canRequestCorrection) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (record) => {
        if (pendingRecordIds.has(record.id)) {
          return (
            <span className="text-xs text-muted-foreground">Correction pending</span>
          )
        }
        return (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              setCorrectionRecord({
                record,
                studentName: `${record.first_name} ${record.last_name}`,
              })
            }
          >
            Request correction
          </Button>
        )
      },
    })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${className} · ${formatDate(session.attendance_date)}`}
        description="Full-day attendance session."
        actions={
          <>
            {backButton}
            {isOpen && canSubmit ? (
              <Button
                size="sm"
                onClick={() => {
                  setActionError(null)
                  setActionOpen('submit')
                }}
              >
                Submit attendance
              </Button>
            ) : null}
            {session.status === 'SUBMITTED' && reviewer ? (
              <Button
                size="sm"
                onClick={() => {
                  setActionError(null)
                  setActionOpen('lock')
                }}
              >
                Lock session
              </Button>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Session details</CardTitle>
          <CardDescription>
            One full-day session for this class and date.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Class">{className}</DetailItem>
            <DetailItem label="Date">{formatDate(session.attendance_date)}</DetailItem>
            <DetailItem label="Status">
              <SessionStatusBadge status={session.status} />
            </DetailItem>
            <DetailItem label="Submitted">
              {formatDateTime(session.submitted_at)}
            </DetailItem>
            <DetailItem label="Locked">{formatDateTime(session.locked_at)}</DetailItem>
            <DetailItem label="Notes" className="sm:col-span-2 lg:col-span-3">
              {session.notes ?? '—'}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Attendance records</CardTitle>
          <CardDescription>
            {isOpen
              ? canMark
                ? 'Enter the status for each student while the session is open.'
                : 'You can view this session. The attendance.mark permission is required to enter attendance.'
              : session.status === 'SUBMITTED'
                ? 'This session is submitted. Direct edits are closed. Use correction requests to change a record.'
                : 'This session is locked. No edits or corrections are allowed.'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {recordsQuery.error ? (
            <Alert variant="destructive" className="mb-3">
              <AlertDescription>{getErrorMessage(recordsQuery.error)}</AlertDescription>
            </Alert>
          ) : null}

          {isOpen && canMark ? (
            rosterQuery.isLoading || recordsQuery.isLoading ? (
              <p className="text-sm text-muted-foreground">Loading students...</p>
            ) : rosterQuery.error ? (
              <Alert variant="destructive">
                <AlertDescription>
                  Could not load the class roster: {getErrorMessage(rosterQuery.error)}
                </AlertDescription>
              </Alert>
            ) : (
              <AttendanceEntryGrid
                key={`${session.id}-${session.status}`}
                sessionId={session.id}
                rows={rows}
              />
            )
          ) : recordsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading records...</p>
          ) : (
            <DataTable
              columns={columns}
              rows={records}
              getRowId={(record) => record.id}
              emptyMessage="No attendance has been recorded for this session yet."
            />
          )}
        </CardContent>
      </Card>

      {correctionRecord ? (
        <CorrectionRequestDialog
          key={correctionRecord.record.id}
          record={correctionRecord.record}
          studentName={correctionRecord.studentName}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCorrectionRecord(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={actionOpen !== null}
        onOpenChange={(open) => {
          if (!open) {
            setActionOpen(null)
          }
        }}
        title={actionOpen === 'submit' ? 'Submit attendance' : 'Lock session'}
        description={
          actionOpen === 'submit'
            ? `Submit attendance for ${className} on ${formatDate(session.attendance_date)}? Direct edits stop after submission. Use correction requests for later changes.`
            : `Lock attendance for ${className} on ${formatDate(session.attendance_date)}? No edits or corrections are allowed after locking. Pending correction requests must be reviewed first.`
        }
        confirmLabel={actionOpen === 'submit' ? 'Submit' : 'Lock session'}
        onConfirm={() => {
          if (actionOpen) {
            actionMutation.mutate(actionOpen)
          }
        }}
        isPending={actionMutation.isPending}
        error={actionError}
      />
    </div>
  )
}

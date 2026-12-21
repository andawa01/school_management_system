import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Save } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

import {
  ATTENDANCE_STATUSES,
  formatAttendanceStatus,
  formatTimeValue,
  toTimeValue,
} from './attendance-rules'

type AttendanceRecord = components['schemas']['AttendanceRecordResponse']
type AttendanceStatus = components['schemas']['AttendanceRecordEntry']['status']

export interface AttendanceRow {
  student_id: string
  admission_number: string
  first_name: string
  last_name: string
  record?: AttendanceRecord
}

interface Entry {
  status: AttendanceStatus | ''
  arrival_time: string
  remarks: string
}

function initialEntry(record?: AttendanceRecord): Entry {
  return {
    status: (record?.status as AttendanceStatus | undefined) ?? '',
    arrival_time: formatTimeValue(record?.arrival_time),
    remarks: record?.remarks ?? '',
  }
}

export function AttendanceEntryGrid({
  sessionId,
  rows,
}: {
  sessionId: string
  rows: AttendanceRow[]
}) {
  const queryClient = useQueryClient()
  const [entries, setEntries] = useState<Record<string, Entry>>(() => {
    const initial: Record<string, Entry> = {}
    for (const row of rows) {
      initial[row.student_id] = initialEntry(row.record)
    }
    return initial
  })
  const [formError, setFormError] = useState<string | null>(null)

  const updateEntry = (studentId: string, patch: Partial<Entry>) => {
    setEntries((current) => {
      const base: Entry = current[studentId] ?? {
        status: '',
        arrival_time: '',
        remarks: '',
      }
      return { ...current, [studentId]: { ...base, ...patch } }
    })
  }

  const mutation = useMutation({
    mutationFn: async (body: components['schemas']['BulkAttendanceRequest']) => {
      const { data } = await api.PUT(
        '/api/v1/attendance/sessions/{session_id}/records',
        {
          params: { path: { session_id: sessionId } },
          body,
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
      toast.success('Attendance saved.')
      setFormError(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const fillMissingPresent = () => {
    setEntries((current) => {
      const next: Record<string, Entry> = {}
      for (const row of rows) {
        const entry = current[row.student_id] ?? initialEntry(row.record)
        next[row.student_id] = entry.status ? entry : { ...entry, status: 'PRESENT' }
      }
      return next
    })
  }

  const save = () => {
    const missing = rows.filter((row) => !entries[row.student_id]?.status)
    if (missing.length > 0) {
      const message = `Choose a status for every student before you save. ${missing.length} student(s) still have no status.`
      setFormError(message)
      toast.error(message)
      return
    }
    setFormError(null)
    mutation.mutate({
      records: rows.map((row) => {
        const entry = entries[row.student_id]
        return {
          student_id: row.student_id,
          status: (entry?.status || 'PRESENT') as AttendanceStatus,
          arrival_time: entry?.arrival_time ? toTimeValue(entry.arrival_time) : null,
          remarks: entry?.remarks.trim() || null,
        }
      }),
    })
  }

  if (rows.length === 0) {
    return (
      <Alert>
        <AlertDescription>
          No students are placed in this class on the attendance date. Placement must
          cover the attendance date before you can record attendance.
        </AlertDescription>
      </Alert>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          Choose a status for each student, then save. You can save and edit again while
          the session is open.
        </p>
        <Button type="button" variant="outline" size="sm" onClick={fillMissingPresent}>
          Fill missing with present
        </Button>
      </div>

      {formError ? (
        <Alert variant="destructive">
          <AlertDescription>{formError}</AlertDescription>
        </Alert>
      ) : null}

      {mutation.isError ? (
        <Alert variant="destructive">
          <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
        </Alert>
      ) : null}

      <div className="rounded-lg border bg-card">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Student</TableHead>
              <TableHead>Admission no.</TableHead>
              <TableHead className="w-44">Status</TableHead>
              <TableHead className="w-36">Arrival time</TableHead>
              <TableHead className="min-w-56">Remarks</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => {
              const entry = entries[row.student_id] ?? initialEntry(row.record)
              const fullName = `${row.first_name} ${row.last_name}`
              return (
                <TableRow key={row.student_id}>
                  <TableCell className="font-medium">{fullName}</TableCell>
                  <TableCell>{row.admission_number}</TableCell>
                  <TableCell>
                    <Select
                      aria-label={`Attendance status for ${fullName}`}
                      value={entry.status}
                      onChange={(event) =>
                        updateEntry(row.student_id, {
                          status: event.target.value as AttendanceStatus | '',
                        })
                      }
                    >
                      <option value="">Choose</option>
                      {ATTENDANCE_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {formatAttendanceStatus(status)}
                        </option>
                      ))}
                    </Select>
                  </TableCell>
                  <TableCell>
                    <Input
                      aria-label={`Arrival time for ${fullName}`}
                      type="time"
                      value={entry.arrival_time}
                      onChange={(event) =>
                        updateEntry(row.student_id, {
                          arrival_time: event.target.value,
                        })
                      }
                    />
                  </TableCell>
                  <TableCell>
                    <Input
                      aria-label={`Remarks for ${fullName}`}
                      maxLength={500}
                      value={entry.remarks}
                      onChange={(event) =>
                        updateEntry(row.student_id, { remarks: event.target.value })
                      }
                    />
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </div>

      <div className="flex justify-end">
        <Button type="button" onClick={save} disabled={mutation.isPending}>
          {mutation.isPending ? (
            <LoaderCircle className="animate-spin" aria-hidden="true" />
          ) : (
            <Save aria-hidden="true" />
          )}
          Save attendance
        </Button>
      </div>
    </div>
  )
}

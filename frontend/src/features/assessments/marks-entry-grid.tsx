import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Save } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

import { gradePreview } from './assessment-rules'

type ExamResult = components['schemas']['ExamResultResponse']
type GradingScale = components['schemas']['GradingScaleResponse']

export interface MarksRow {
  student_id: string
  admission_number: string
  first_name: string
  last_name: string
  result?: ExamResult
}

interface Entry {
  marks: string
  remarks: string
}

function initialEntry(result?: ExamResult): Entry {
  return {
    marks: result ? String(result.marks_obtained) : '',
    remarks: result?.remarks ?? '',
  }
}

export function MarksEntryGrid({
  assessmentId,
  maximumMarks,
  scale,
  rows,
}: {
  assessmentId: string
  maximumMarks: number
  scale: GradingScale | null
  rows: MarksRow[]
}) {
  const queryClient = useQueryClient()
  const [entries, setEntries] = useState<Record<string, Entry>>(() => {
    const initial: Record<string, Entry> = {}
    for (const row of rows) {
      initial[row.student_id] = initialEntry(row.result)
    }
    return initial
  })
  const [formError, setFormError] = useState<string | null>(null)

  const updateEntry = (studentId: string, patch: Partial<Entry>) => {
    setEntries((current) => {
      const base: Entry = current[studentId] ?? { marks: '', remarks: '' }
      return { ...current, [studentId]: { ...base, ...patch } }
    })
  }

  const mutation = useMutation({
    mutationFn: async (body: components['schemas']['BulkResultsRequest']) => {
      const { data } = await api.PUT('/api/v1/assessments/{assessment_id}/results', {
        params: { path: { assessment_id: assessmentId } },
        body,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      void queryClient.invalidateQueries({ queryKey: ['results'] })
      toast.success('Marks saved.')
      setFormError(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const save = () => {
    const problems: string[] = []
    const results: components['schemas']['BulkResultsRequest']['results'] = []

    for (const row of rows) {
      const entry = entries[row.student_id] ?? initialEntry(row.result)
      const raw = entry.marks.trim()
      if (raw === '') {
        continue
      }
      const name = `${row.first_name} ${row.last_name}`
      if (!/^\d+$/.test(raw)) {
        problems.push(`${name}: enter whole marks.`)
        continue
      }
      const marks = Number(raw)
      if (marks < 0 || marks > maximumMarks) {
        problems.push(`${name}: marks must be between 0 and ${maximumMarks}.`)
        continue
      }
      results.push({
        student_id: row.student_id,
        marks_obtained: marks,
        remarks: entry.remarks.trim() || null,
      })
    }

    if (problems.length > 0) {
      setFormError(problems.join(' '))
      toast.error(problems[0])
      return
    }
    if (results.length === 0) {
      const message = 'Enter marks for at least one student before you save.'
      setFormError(message)
      toast.error(message)
      return
    }
    setFormError(null)
    mutation.mutate({ results })
  }

  if (rows.length === 0) {
    return (
      <Alert>
        <AlertDescription>
          No students are placed in this class for this academic year. Enroll and place
          students in Enrollment before you enter marks.
        </AlertDescription>
      </Alert>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          Enter marks for the students you want to save. Leave a student blank to skip
          them. You can save and edit again while the assessment is open for entry.
        </p>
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
              <TableHead className="w-36">Marks / {maximumMarks}</TableHead>
              <TableHead className="w-28">Grade</TableHead>
              <TableHead className="min-w-56">Remarks</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => {
              const entry = entries[row.student_id] ?? initialEntry(row.result)
              const fullName = `${row.first_name} ${row.last_name}`
              const raw = entry.marks.trim()
              const preview =
                /^\d+$/.test(raw) && Number(raw) <= maximumMarks
                  ? gradePreview(scale?.levels ?? [], Number(raw), maximumMarks)
                  : null
              return (
                <TableRow key={row.student_id}>
                  <TableCell className="font-medium">{fullName}</TableCell>
                  <TableCell>{row.admission_number}</TableCell>
                  <TableCell>
                    <Input
                      aria-label={`Marks for ${fullName}`}
                      type="number"
                      min={0}
                      max={maximumMarks}
                      step={1}
                      inputMode="numeric"
                      value={entry.marks}
                      onChange={(event) =>
                        updateEntry(row.student_id, { marks: event.target.value })
                      }
                    />
                  </TableCell>
                  <TableCell>
                    {preview ? `${preview.grade} · ${preview.points}` : '—'}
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
          Save marks
        </Button>
      </div>
    </div>
  )
}

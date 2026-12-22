import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { useYearTerms } from '@/features/assessments/assessment-lookups'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDate } from '@/lib/format'

type AcademicYear = components['schemas']['AcademicYearResponse']
type PublishedResult = components['schemas']['PublishedResultResponse']

export function ReportCardTab({ year }: { year: AcademicYear }) {
  const [studentId, setStudentId] = useState('')
  const [termId, setTermId] = useState('')

  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []
  const termsQuery = useYearTerms(year.id)
  const terms = termsQuery.data ?? []

  const reportQuery = useQuery({
    queryKey: ['results', 'report-card', studentId, termId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/results/report-card', {
        params: { query: { student_id: studentId, academic_term_id: termId } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(studentId && termId),
  })
  const report = reportQuery.data
  const term = terms.find((item) => item.id === termId)

  const columns: DataTableColumn<PublishedResult>[] = [
    {
      key: 'subject',
      header: 'Subject',
      cell: (row) => `${row.subject_code} · ${row.subject_name}`,
    },
    {
      key: 'assessment',
      header: 'Assessment',
      cell: (row) => <span className="font-medium">{row.assessment_title}</span>,
    },
    {
      key: 'date',
      header: 'Date',
      cell: (row) => formatDate(row.assessment_date),
    },
    {
      key: 'marks',
      header: 'Marks',
      cell: (row) => `${row.marks_obtained} / ${row.maximum_marks}`,
    },
    {
      key: 'percentage',
      header: 'Percentage',
      cell: (row) => `${row.percentage.toFixed(1)}%`,
    },
    {
      key: 'grade',
      header: 'Grade',
      cell: (row) => row.grade_snapshot ?? '—',
    },
    {
      key: 'points',
      header: 'Points',
      cell: (row) => row.points_snapshot ?? '—',
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Report card preview · {year.name}</CardTitle>
        <CardDescription>
          Choose a student and a term. The preview shows published results only.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          <Select
            aria-label="Student"
            className="sm:w-72"
            value={studentId}
            onChange={(event) => setStudentId(event.target.value)}
          >
            <option value="">
              {studentsQuery.isLoading ? 'Loading students...' : 'Choose a student'}
            </option>
            {students.map((student) => (
              <option key={student.id} value={student.id}>
                {studentLabel(students, student.id)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Term"
            className="sm:w-56"
            value={termId}
            onChange={(event) => setTermId(event.target.value)}
          >
            <option value="">
              {termsQuery.isLoading ? 'Loading terms...' : 'Choose a term'}
            </option>
            {terms.map((item) => (
              <option key={item.id} value={item.id}>
                Term {item.term_number} · {item.name}
              </option>
            ))}
          </Select>
        </div>

        {studentsQuery.error || termsQuery.error ? (
          <Alert variant="destructive">
            <AlertDescription>
              {getErrorMessage(studentsQuery.error ?? termsQuery.error)}
            </AlertDescription>
          </Alert>
        ) : null}

        {!studentId || !termId ? (
          <p className="text-sm text-muted-foreground">
            Choose a student and a term to preview the report card.
          </p>
        ) : reportQuery.isLoading ? (
          <p className="text-sm text-muted-foreground">Loading report card...</p>
        ) : reportQuery.error || !report ? (
          <Alert variant="destructive">
            <AlertDescription>
              {reportQuery.error
                ? getErrorMessage(reportQuery.error)
                : 'The report card could not be loaded.'}
            </AlertDescription>
          </Alert>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-lg font-semibold">
                  {report.first_name} {report.last_name}
                </h2>
                <p className="text-sm text-muted-foreground">
                  Admission no. {report.admission_number}
                </p>
              </div>
              <div className="text-right text-sm">
                <p className="font-medium">
                  {term ? `Term ${term.term_number} · ${term.name}` : 'Term'}
                </p>
                <p className="text-muted-foreground">{year.name}</p>
              </div>
            </div>

            {report.results.length === 0 ? (
              <Alert>
                <AlertDescription>
                  No published results for this student in this term.
                </AlertDescription>
              </Alert>
            ) : (
              <DataTable
                columns={columns}
                rows={report.results}
                getRowId={(row) => row.result_id}
              />
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-md border p-3">
                <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                  Total points
                </p>
                <p className="text-xl font-semibold">{report.total_points}</p>
              </div>
              <div className="rounded-md border p-3">
                <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                  Average percentage
                </p>
                <p className="text-xl font-semibold">
                  {report.average_percentage.toFixed(2)}%
                </p>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

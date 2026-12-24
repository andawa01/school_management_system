import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useYearTerms } from '@/features/assessments/assessment-lookups'
import {
  studentLabel,
  useAcademicYears,
  useClassSectionNames,
  useClassSections,
  useStudentsList,
} from '@/features/enrollment/lookups'

import { useAttendanceReport } from './report-lookups'

type AttendanceReportItem = components['schemas']['AttendanceReportItem']

export function AttendanceReportsTab() {
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  const termsQuery = useYearTerms(selectedYear?.id ?? '')
  const terms = termsQuery.data ?? []
  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []

  const [termId, setTermId] = useState('')
  const [classSectionId, setClassSectionId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const reportQuery = useAttendanceReport({
    academicYearId: selectedYear?.id ?? '',
    academicTermId: termId || undefined,
    classSectionId: classSectionId || undefined,
    studentId: studentId || undefined,
    fromDate: fromDate || undefined,
    toDate: toDate || undefined,
    search,
    page,
  })
  const report = reportQuery.data
  const pageCount = pageCountOf(report?.total ?? 0)

  const columns: DataTableColumn<AttendanceReportItem>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (item) => item.admission_number,
    },
    {
      key: 'full_name',
      header: 'Name',
      cell: (item) => <span className="font-medium">{item.full_name}</span>,
    },
    {
      key: 'present',
      header: 'Present',
      className: 'text-right',
      cell: (i) => i.present,
    },
    { key: 'absent', header: 'Absent', className: 'text-right', cell: (i) => i.absent },
    { key: 'late', header: 'Late', className: 'text-right', cell: (i) => i.late },
    {
      key: 'excused',
      header: 'Excused',
      className: 'text-right',
      cell: (i) => i.excused,
    },
    {
      key: 'half_day',
      header: 'Half day',
      className: 'text-right',
      cell: (i) => i.half_day,
    },
    { key: 'total', header: 'Total', className: 'text-right', cell: (i) => i.total },
    {
      key: 'rate',
      header: 'Rate',
      className: 'text-right',
      cell: (item) => `${item.attendance_rate}%`,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Attendance report</CardTitle>
        <CardDescription>
          Attendance counts and rate for each student in the selected period.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {yearsQuery.isLoading ? (
          <p className="text-sm text-muted-foreground">Loading academic years...</p>
        ) : yearsQuery.error ? (
          <Alert variant="destructive">
            <AlertDescription>{getErrorMessage(yearsQuery.error)}</AlertDescription>
          </Alert>
        ) : !selectedYear ? (
          <Alert>
            <AlertDescription>
              Add an academic year in Academics before you view attendance reports.
            </AlertDescription>
          </Alert>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="space-y-1">
                <label htmlFor="attendance-report-year" className="text-sm font-medium">
                  Academic year
                </label>
                <Select
                  id="attendance-report-year"
                  value={selectedYear.id}
                  onChange={(event) => {
                    setYearId(event.target.value)
                    setTermId('')
                    setPage(1)
                  }}
                >
                  {years.map((year) => (
                    <option key={year.id} value={year.id}>
                      {year.name}
                      {year.is_current ? ' (current)' : ''}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <label htmlFor="attendance-report-term" className="text-sm font-medium">
                  Term
                </label>
                <Select
                  id="attendance-report-term"
                  value={termId}
                  onChange={(event) => {
                    setTermId(event.target.value)
                    setPage(1)
                  }}
                >
                  <option value="">All terms</option>
                  {terms.map((term) => (
                    <option key={term.id} value={term.id}>
                      Term {term.term_number} · {term.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <label
                  htmlFor="attendance-report-class"
                  className="text-sm font-medium"
                >
                  Class
                </label>
                <Select
                  id="attendance-report-class"
                  value={classSectionId}
                  onChange={(event) => {
                    setClassSectionId(event.target.value)
                    setPage(1)
                  }}
                >
                  <option value="">All classes</option>
                  {sections.map((section) => (
                    <option key={section.id} value={section.id}>
                      {sectionNames.get(section.id) ?? section.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <label
                  htmlFor="attendance-report-student"
                  className="text-sm font-medium"
                >
                  Student
                </label>
                <Select
                  id="attendance-report-student"
                  value={studentId}
                  onChange={(event) => {
                    setStudentId(event.target.value)
                    setPage(1)
                  }}
                >
                  <option value="">All students</option>
                  {students.map((student) => (
                    <option key={student.id} value={student.id}>
                      {studentLabel(students, student.id)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <label htmlFor="attendance-report-from" className="text-sm font-medium">
                  From date
                </label>
                <Input
                  id="attendance-report-from"
                  type="date"
                  value={fromDate}
                  onChange={(event) => {
                    setFromDate(event.target.value)
                    setPage(1)
                  }}
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="attendance-report-to" className="text-sm font-medium">
                  To date
                </label>
                <Input
                  id="attendance-report-to"
                  type="date"
                  value={toDate}
                  onChange={(event) => {
                    setToDate(event.target.value)
                    setPage(1)
                  }}
                />
              </div>
            </div>

            {report ? (
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <p className="text-sm text-muted-foreground">Students</p>
                  <p className="text-xl font-semibold">
                    {report.summary.student_count}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Attendance records</p>
                  <p className="text-xl font-semibold">
                    {report.summary.total_records}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Attendance rate</p>
                  <p className="text-xl font-semibold">
                    {report.summary.attendance_rate}%
                  </p>
                </div>
              </div>
            ) : null}

            <SearchForm
              value={searchInput}
              onChange={setSearchInput}
              onSubmit={() => {
                setSearch(searchInput.trim())
                setPage(1)
              }}
              placeholder="Search by student name or number"
              ariaLabel="Search attendance report"
            />

            <DataTable
              columns={columns}
              rows={report?.items ?? []}
              getRowId={(item) => item.student_id}
              isLoading={reportQuery.isLoading}
              error={reportQuery.error ? getErrorMessage(reportQuery.error) : null}
              emptyMessage="No attendance records match the filters."
              caption="Attendance report"
              page={page}
              pageCount={pageCount}
              onPageChange={setPage}
            />
          </>
        )}
      </CardContent>
    </Card>
  )
}

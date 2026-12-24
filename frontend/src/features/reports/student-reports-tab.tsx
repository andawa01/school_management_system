import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import {
  useAcademicYears,
  useClassSectionNames,
  useClassSections,
} from '@/features/enrollment/lookups'
import { formatDate, formatEnumLabel } from '@/lib/format'

import { useStudentReport } from './report-lookups'
import { STUDENT_STATUS_VALUES } from './report-rules'

type StudentReportItem = components['schemas']['StudentReportItem']

export function StudentReportsTab() {
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()

  const [status, setStatus] = useState('')
  const [academicYearId, setAcademicYearId] = useState('')
  const [classSectionId, setClassSectionId] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const reportQuery = useStudentReport({
    status: status || undefined,
    search: search || undefined,
    academicYearId: academicYearId || undefined,
    classSectionId: classSectionId || undefined,
    page,
  })
  const report = reportQuery.data
  const pageCount = pageCountOf(report?.total ?? 0)

  const columns: DataTableColumn<StudentReportItem>[] = [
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
      key: 'admission_date',
      header: 'Admitted',
      cell: (item) => formatDate(item.admission_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (item) => formatEnumLabel(item.status),
    },
    {
      key: 'current_class',
      header: 'Current class',
      cell: (item) => item.current_class ?? '—',
    },
  ]

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Student report</CardTitle>
          <CardDescription>
            Students with their status and current class.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-end"
            onSubmit={(event) => {
              event.preventDefault()
              setSearch(searchInput.trim())
              setPage(1)
            }}
          >
            <div className="space-y-1">
              <label htmlFor="student-report-status" className="text-sm font-medium">
                Status
              </label>
              <Select
                id="student-report-status"
                className="lg:w-40"
                value={status}
                onChange={(event) => {
                  setStatus(event.target.value)
                  setPage(1)
                }}
              >
                <option value="">All</option>
                {STUDENT_STATUS_VALUES.map((item) => (
                  <option key={item} value={item}>
                    {formatEnumLabel(item)}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <label htmlFor="student-report-year" className="text-sm font-medium">
                Academic year
              </label>
              <Select
                id="student-report-year"
                className="lg:w-48"
                value={academicYearId}
                onChange={(event) => {
                  setAcademicYearId(event.target.value)
                  setPage(1)
                }}
              >
                <option value="">All years</option>
                {years.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.name}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <label htmlFor="student-report-class" className="text-sm font-medium">
                Class
              </label>
              <Select
                id="student-report-class"
                className="lg:w-48"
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
              <label htmlFor="student-report-search" className="text-sm font-medium">
                Search
              </label>
              <Input
                id="student-report-search"
                placeholder="Name or admission number"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
            </div>

            <Button type="submit" variant="outline">
              Apply
            </Button>
          </form>

          {report ? (
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <p className="text-sm text-muted-foreground">Total students</p>
                <p className="text-xl font-semibold">{report.summary.total_students}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Active students</p>
                <p className="text-xl font-semibold">
                  {report.summary.active_students}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">By status</p>
                <p className="text-sm">
                  {Object.entries(report.summary.by_status)
                    .map(([key, count]) => `${formatEnumLabel(key)}: ${count}`)
                    .join(' · ') || '—'}
                </p>
              </div>
            </div>
          ) : null}

          <DataTable
            columns={columns}
            rows={report?.items ?? []}
            getRowId={(item) => item.student_id}
            isLoading={reportQuery.isLoading}
            error={reportQuery.error ? getErrorMessage(reportQuery.error) : null}
            emptyMessage="No students match the filters."
            caption="Student report"
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>
    </div>
  )
}

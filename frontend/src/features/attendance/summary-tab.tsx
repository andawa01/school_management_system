import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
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
import { useClassSectionNames, useClassSections } from '@/features/enrollment/lookups'

type SummaryRow = components['schemas']['AttendanceSummaryResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']

export function SummaryTab({ year }: { year: AcademicYear }) {
  const [classId, setClassId] = useState('')
  const [termId, setTermId] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()

  const termsQuery = useQuery({
    queryKey: ['academics', 'terms', year.id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/academic-years/{year_id}/terms', {
        params: { path: { year_id: year.id } },
      })
      return data ?? []
    },
  })
  const terms = termsQuery.data ?? []

  const summaryQuery = useQuery({
    queryKey: [
      'attendance',
      'summary',
      year.id,
      classId,
      termId,
      fromDate,
      toDate,
      search,
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/attendance/summary', {
        params: {
          query: {
            academic_year_id: year.id,
            class_section_id: classId || undefined,
            academic_term_id: termId || undefined,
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
  const rows = summaryQuery.data?.items ?? []
  const pageCount = pageCountOf(summaryQuery.data?.total ?? 0)

  const hasFilters = classId !== '' || termId !== '' || fromDate !== '' || toDate !== ''

  const columns: DataTableColumn<SummaryRow>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (row) => <span className="font-medium">{row.admission_number}</span>,
    },
    {
      key: 'name',
      header: 'Name',
      cell: (row) => `${row.first_name} ${row.last_name}`,
    },
    { key: 'present', header: 'Present', cell: (row) => row.present },
    { key: 'absent', header: 'Absent', cell: (row) => row.absent },
    { key: 'late', header: 'Late', cell: (row) => row.late },
    { key: 'excused', header: 'Excused', cell: (row) => row.excused },
    { key: 'half_day', header: 'Half day', cell: (row) => row.half_day },
    { key: 'total', header: 'Total', cell: (row) => row.total },
    {
      key: 'rate',
      header: 'Rate',
      cell: (row) => `${row.attendance_rate.toFixed(1)}%`,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Attendance summary · {year.name}</CardTitle>
        <CardDescription>
          Counts and attendance rate per student from submitted and locked sessions.
          Present, late and half day count as attended.
        </CardDescription>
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
            aria-label="Filter by term"
            className="lg:w-48"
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
          <div className="flex items-center gap-2">
            <label htmlFor="summary-from" className="text-sm text-muted-foreground">
              From
            </label>
            <Input
              id="summary-from"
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
            <label htmlFor="summary-to" className="text-sm text-muted-foreground">
              To
            </label>
            <Input
              id="summary-to"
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
                setTermId('')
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
          placeholder="Search by student name or number"
          ariaLabel="Search attendance summary"
        />

        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.student_id}
          isLoading={summaryQuery.isLoading}
          error={
            summaryQuery.error
              ? getErrorMessage(summaryQuery.error)
              : termsQuery.error
                ? getErrorMessage(termsQuery.error)
                : null
          }
          emptyMessage="No submitted attendance for these filters yet."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>
    </Card>
  )
}

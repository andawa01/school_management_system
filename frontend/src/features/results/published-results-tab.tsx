import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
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
import { Select } from '@/components/ui/select'
import { useYearTerms } from '@/features/assessments/assessment-lookups'
import {
  useClassSectionNames,
  useClassSections,
  useSubjectsList,
} from '@/features/enrollment/lookups'
import { formatDate, formatDateTime } from '@/lib/format'

type PublishedResult = components['schemas']['PublishedResultResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']

export function PublishedResultsTab({ year }: { year: AcademicYear }) {
  const [termId, setTermId] = useState('')
  const [classId, setClassId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const termsQuery = useYearTerms(year.id)
  const sectionsQuery = useClassSections()
  const subjectsQuery = useSubjectsList()
  const { names: sectionNames } = useClassSectionNames()
  const terms = termsQuery.data ?? []
  const sections = sectionsQuery.data ?? []
  const subjects = subjectsQuery.data ?? []

  const resultsQuery = useQuery({
    queryKey: [
      'results',
      'published',
      year.id,
      termId,
      classId,
      subjectId,
      search,
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/results/published', {
        params: {
          query: {
            academic_year_id: year.id,
            academic_term_id: termId || undefined,
            class_section_id: classId || undefined,
            subject_id: subjectId || undefined,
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
  const rows = resultsQuery.data?.items ?? []
  const pageCount = pageCountOf(resultsQuery.data?.total ?? 0)

  const hasFilters = termId !== '' || classId !== '' || subjectId !== ''

  const columns: DataTableColumn<PublishedResult>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (row) => (
        <span className="font-medium">
          {row.first_name} {row.last_name}
        </span>
      ),
    },
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (row) => row.admission_number,
    },
    {
      key: 'class',
      header: 'Class',
      cell: (row) => sectionNames.get(row.class_section_id) ?? row.class_section_name,
    },
    {
      key: 'subject',
      header: 'Subject',
      cell: (row) => `${row.subject_code} · ${row.subject_name}`,
    },
    {
      key: 'assessment',
      header: 'Assessment',
      cell: (row) => (
        <Link
          to={`/app/assessments/${row.assessment_id}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {row.assessment_title}
        </Link>
      ),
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
    {
      key: 'published',
      header: 'Published',
      cell: (row) => formatDateTime(row.published_at),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Published results · {year.name}</CardTitle>
        <CardDescription>
          Results from published assessments. Only published results appear here.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap">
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
          <Select
            aria-label="Filter by class"
            className="lg:w-56"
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
            aria-label="Filter by subject"
            className="lg:w-56"
            value={subjectId}
            onChange={(event) => {
              setSubjectId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All subjects</option>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.code} · {subject.name}
              </option>
            ))}
          </Select>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setTermId('')
                setClassId('')
                setSubjectId('')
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
          placeholder="Search by student, subject, class or title"
          ariaLabel="Search published results"
        />

        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.result_id}
          isLoading={
            resultsQuery.isLoading || sectionsQuery.isLoading || subjectsQuery.isLoading
          }
          error={
            resultsQuery.error
              ? getErrorMessage(resultsQuery.error)
              : termsQuery.error
                ? getErrorMessage(termsQuery.error)
                : null
          }
          emptyMessage={
            hasFilters || search
              ? 'No published results match these filters.'
              : 'No published results for this academic year yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>
    </Card>
  )
}

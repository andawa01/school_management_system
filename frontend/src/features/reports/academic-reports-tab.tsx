import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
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
  studentLabel,
  useAcademicYears,
  useClassSectionNames,
  useClassSections,
  useStudentsList,
  useSubjectsList,
} from '@/features/enrollment/lookups'

import { useAcademicReport } from './report-lookups'

type AcademicReportItem = components['schemas']['AcademicReportItem']

export function AcademicReportsTab() {
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear = years.find((year) => year.id === yearId) ?? null
  const termsQuery = useYearTerms(selectedYear?.id ?? '')
  const terms = termsQuery.data ?? []
  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const subjectsQuery = useSubjectsList()
  const subjects = subjectsQuery.data ?? []
  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []

  const [termId, setTermId] = useState('')
  const [classSectionId, setClassSectionId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const reportQuery = useAcademicReport({
    academicYearId: selectedYear?.id,
    academicTermId: termId || undefined,
    classSectionId: classSectionId || undefined,
    subjectId: subjectId || undefined,
    studentId: studentId || undefined,
    search,
    page,
  })
  const report = reportQuery.data
  const pageCount = pageCountOf(report?.total ?? 0)

  const columns: DataTableColumn<AcademicReportItem>[] = [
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
      key: 'assessment_count',
      header: 'Assessments',
      className: 'text-right',
      cell: (item) => item.assessment_count,
    },
    {
      key: 'average_percentage',
      header: 'Average %',
      className: 'text-right',
      cell: (item) => `${item.average_percentage}%`,
    },
    {
      key: 'total_points',
      header: 'Total points',
      className: 'text-right',
      cell: (item) => item.total_points,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Academic report</CardTitle>
        <CardDescription>
          Published results per student, grouped by the selected filters.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div className="space-y-1">
            <label htmlFor="academic-report-year" className="text-sm font-medium">
              Academic year
            </label>
            <Select
              id="academic-report-year"
              value={selectedYear?.id ?? ''}
              onChange={(event) => {
                setYearId(event.target.value)
                setTermId('')
                setPage(1)
              }}
            >
              <option value="">All years</option>
              {years.map((year) => (
                <option key={year.id} value={year.id}>
                  {year.name}
                  {year.is_current ? ' (current)' : ''}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1">
            <label htmlFor="academic-report-term" className="text-sm font-medium">
              Term
            </label>
            <Select
              id="academic-report-term"
              value={termId}
              onChange={(event) => {
                setTermId(event.target.value)
                setPage(1)
              }}
              disabled={!selectedYear}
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
            <label htmlFor="academic-report-class" className="text-sm font-medium">
              Class
            </label>
            <Select
              id="academic-report-class"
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
            <label htmlFor="academic-report-subject" className="text-sm font-medium">
              Subject
            </label>
            <Select
              id="academic-report-subject"
              value={subjectId}
              onChange={(event) => {
                setSubjectId(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All subjects</option>
              {subjects.map((subject) => (
                <option key={subject.id} value={subject.id}>
                  {subject.name}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1">
            <label htmlFor="academic-report-student" className="text-sm font-medium">
              Student
            </label>
            <Select
              id="academic-report-student"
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
        </div>

        {report ? (
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <p className="text-sm text-muted-foreground">Students</p>
              <p className="text-xl font-semibold">{report.summary.student_count}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Results</p>
              <p className="text-xl font-semibold">{report.summary.result_count}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Average</p>
              <p className="text-xl font-semibold">
                {report.summary.average_percentage}%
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
          placeholder="Search by student, subject, class or title"
          ariaLabel="Search academic report"
        />

        <DataTable
          columns={columns}
          rows={report?.items ?? []}
          getRowId={(item) => item.student_id}
          isLoading={reportQuery.isLoading}
          error={reportQuery.error ? getErrorMessage(reportQuery.error) : null}
          emptyMessage="No published results match the filters."
          caption="Academic report"
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>
    </Card>
  )
}

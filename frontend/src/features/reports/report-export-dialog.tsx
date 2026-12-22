import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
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
import { useYearTerms } from '@/features/assessments/assessment-lookups'
import { useAuth } from '@/features/auth/use-auth'
import {
  studentLabel,
  useAcademicYears,
  useClassSectionNames,
  useClassSections,
  useStudentsList,
  useSubjectsList,
} from '@/features/enrollment/lookups'

import {
  EXPORT_FORMAT_VALUES,
  FINANCIAL_SECTION_LABELS,
  FINANCIAL_SECTION_VALUES,
  REPORT_TYPE_LABELS,
  REPORT_TYPE_PERMISSIONS,
  REPORT_TYPE_VALUES,
  STAFF_EMPLOYMENT_STATUS_VALUES,
  STUDENT_STATUS_VALUES,
  type ExportFormat,
  type FinancialSection,
  type ReportType,
} from './report-rules'
import { formatEnumLabel } from '@/lib/format'

export function ReportExportDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const permissions = user?.permissions ?? []
  const allowedTypes = REPORT_TYPE_VALUES.filter((type) =>
    permissions.includes(REPORT_TYPE_PERMISSIONS[type]),
  )

  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const subjectsQuery = useSubjectsList()
  const subjects = subjectsQuery.data ?? []
  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []

  const [reportType, setReportType] = useState<ReportType>(
    allowedTypes[0] ?? 'STUDENT_SUMMARY',
  )
  const [fileFormat, setFileFormat] = useState<ExportFormat>('PDF')
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null
  const termsQuery = useYearTerms(selectedYear?.id ?? '')
  const terms = termsQuery.data ?? []

  const [termId, setTermId] = useState('')
  const [classSectionId, setClassSectionId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [status, setStatus] = useState('')
  const [employmentStatus, setEmploymentStatus] = useState('')
  const [financialSection, setFinancialSection] =
    useState<FinancialSection>('student_balances')
  const [search, setSearch] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  const needsYear =
    reportType === 'ATTENDANCE_SUMMARY' ||
    reportType === 'STUDENT_SUMMARY' ||
    reportType === 'ACADEMIC_SUMMARY' ||
    reportType === 'FINANCIAL_SUMMARY'
  const showsTerm =
    reportType === 'ATTENDANCE_SUMMARY' ||
    reportType === 'ACADEMIC_SUMMARY' ||
    reportType === 'REPORT_CARD' ||
    reportType === 'FINANCIAL_SUMMARY'
  const showsDates =
    reportType === 'ATTENDANCE_SUMMARY' || reportType === 'FINANCIAL_SUMMARY'

  const mutation = useMutation({
    mutationFn: async () => {
      const config: Record<string, string> = {}
      const add = (key: string, value: string) => {
        if (value) {
          config[key] = value
        }
      }

      if (reportType === 'STUDENT_SUMMARY') {
        add('status', status)
        add('search', search.trim())
        add('academic_year_id', selectedYear?.id ?? '')
        add('class_section_id', classSectionId)
      } else if (reportType === 'ATTENDANCE_SUMMARY') {
        if (!selectedYear) {
          throw new Error('Choose an academic year.')
        }
        add('academic_year_id', selectedYear.id)
        add('academic_term_id', termId)
        add('class_section_id', classSectionId)
        add('student_id', studentId)
        add('from_date', dateFrom)
        add('to_date', dateTo)
      } else if (reportType === 'ACADEMIC_SUMMARY') {
        add('academic_year_id', selectedYear?.id ?? '')
        add('academic_term_id', termId)
        add('class_section_id', classSectionId)
        add('subject_id', subjectId)
        add('student_id', studentId)
      } else if (reportType === 'REPORT_CARD') {
        if (!studentId) {
          throw new Error('Choose a student.')
        }
        if (!termId) {
          throw new Error('Choose an academic term.')
        }
        add('student_id', studentId)
        add('academic_term_id', termId)
      } else if (reportType === 'FINANCIAL_SUMMARY') {
        add('section', financialSection)
        add('academic_year_id', selectedYear?.id ?? '')
        add('academic_term_id', termId)
        add('student_id', studentId)
        add('from_date', dateFrom)
        add('to_date', dateTo)
      } else if (reportType === 'STAFF_SUMMARY') {
        add('search', search.trim())
        add('employment_status', employmentStatus)
      }

      const { data } = await api.POST('/api/v1/report-exports', {
        body: {
          report_type: reportType,
          file_format: fileFormat,
          filter_config: config,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['reports', 'exports'] })
      toast.success(
        created.status === 'COMPLETED'
          ? 'Report export is ready to download.'
          : 'Report export requested. It will be ready soon.',
      )
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>New report export</DialogTitle>
          <DialogDescription>
            Export a report as PDF, XLSX or CSV. The file is private and expires after a
            set time.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={(event) => {
            event.preventDefault()
            mutation.mutate()
          }}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Report" htmlFor="export-report-type" required>
              <Select
                id="export-report-type"
                value={reportType}
                onChange={(event) => setReportType(event.target.value as ReportType)}
              >
                {allowedTypes.map((type) => (
                  <option key={type} value={type}>
                    {REPORT_TYPE_LABELS[type]}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField label="File format" htmlFor="export-format" required>
              <Select
                id="export-format"
                value={fileFormat}
                onChange={(event) => setFileFormat(event.target.value as ExportFormat)}
              >
                {EXPORT_FORMAT_VALUES.map((format) => (
                  <option key={format} value={format}>
                    {format}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          {needsYear ? (
            <FormField label="Academic year" htmlFor="export-year">
              <Select
                id="export-year"
                value={selectedYear?.id ?? ''}
                onChange={(event) => {
                  setYearId(event.target.value)
                  setTermId('')
                }}
              >
                <option value="">No year filter</option>
                {years.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.name}
                    {year.is_current ? ' (current)' : ''}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {showsTerm ? (
            <FormField
              label="Academic term"
              htmlFor="export-term"
              required={reportType === 'REPORT_CARD'}
            >
              <Select
                id="export-term"
                value={termId}
                onChange={(event) => setTermId(event.target.value)}
              >
                <option value="">No term filter</option>
                {terms.map((term) => (
                  <option key={term.id} value={term.id}>
                    Term {term.term_number} · {term.name}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType === 'FINANCIAL_SUMMARY' ? (
            <FormField label="Financial section" htmlFor="export-financial-section">
              <Select
                id="export-financial-section"
                value={financialSection}
                onChange={(event) =>
                  setFinancialSection(event.target.value as FinancialSection)
                }
              >
                {FINANCIAL_SECTION_VALUES.map((value) => (
                  <option key={value} value={value}>
                    {FINANCIAL_SECTION_LABELS[value]}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType === 'STUDENT_SUMMARY' ? (
            <FormField label="Student status" htmlFor="export-student-status">
              <Select
                id="export-student-status"
                value={status}
                onChange={(event) => setStatus(event.target.value)}
              >
                <option value="">All</option>
                {STUDENT_STATUS_VALUES.map((item) => (
                  <option key={item} value={item}>
                    {formatEnumLabel(item)}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType === 'STAFF_SUMMARY' ? (
            <FormField label="Employment status" htmlFor="export-staff-status">
              <Select
                id="export-staff-status"
                value={employmentStatus}
                onChange={(event) => setEmploymentStatus(event.target.value)}
              >
                <option value="">All</option>
                {STAFF_EMPLOYMENT_STATUS_VALUES.map((item) => (
                  <option key={item} value={item}>
                    {formatEnumLabel(item)}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType === 'ATTENDANCE_SUMMARY' ||
          reportType === 'ACADEMIC_SUMMARY' ||
          reportType === 'REPORT_CARD' ? (
            <FormField label="Class" htmlFor="export-class">
              <Select
                id="export-class"
                value={classSectionId}
                onChange={(event) => setClassSectionId(event.target.value)}
              >
                <option value="">All classes</option>
                {sections.map((section) => (
                  <option key={section.id} value={section.id}>
                    {sectionNames.get(section.id) ?? section.name}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType === 'ACADEMIC_SUMMARY' ? (
            <FormField label="Subject" htmlFor="export-subject">
              <Select
                id="export-subject"
                value={subjectId}
                onChange={(event) => setSubjectId(event.target.value)}
              >
                <option value="">All subjects</option>
                {subjects.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {reportType !== 'STAFF_SUMMARY' ? (
            <FormField
              label="Student"
              htmlFor="export-student"
              required={reportType === 'REPORT_CARD'}
            >
              <Select
                id="export-student"
                value={studentId}
                onChange={(event) => setStudentId(event.target.value)}
              >
                <option value="">All students</option>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {studentLabel(students, student.id)}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          {showsDates ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="From date" htmlFor="export-from">
                <Input
                  id="export-from"
                  type="date"
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                />
              </FormField>
              <FormField label="To date" htmlFor="export-to">
                <Input
                  id="export-to"
                  type="date"
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                />
              </FormField>
            </div>
          ) : null}

          {reportType === 'STUDENT_SUMMARY' || reportType === 'STAFF_SUMMARY' ? (
            <FormField label="Search" htmlFor="export-search">
              <Input
                id="export-search"
                placeholder="Name or number"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </FormField>
          ) : null}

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
              Request export
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'
import { RecordStatusBadge } from '@/features/people/record-status-badge'
import { formatDate } from '@/lib/format'

import { StudentFormDialog } from './student-form-dialog'

type Student = components['schemas']['StudentResponse']

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'ACTIVE', label: 'Active' },
  { value: 'INACTIVE', label: 'Inactive' },
  { value: 'ARCHIVED', label: 'Archived' },
]

export function StudentsPage() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canCreate = user?.permissions.includes('students.create') ?? false
  const canUpdate = user?.permissions.includes('students.update') ?? false
  const canArchive = user?.permissions.includes('students.archive') ?? false

  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; student: Student } | null
  >(null)
  const [archiveTarget, setArchiveTarget] = useState<Student | null>(null)
  const [archiveError, setArchiveError] = useState<string | null>(null)

  const studentsQuery = useQuery({
    queryKey: ['students', { status, search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/students', {
        params: {
          query: {
            status: status || undefined,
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
  const students = studentsQuery.data?.items ?? []
  const total = studentsQuery.data?.total ?? 0
  const pageCount = pageCountOf(total)

  const archiveMutation = useMutation({
    mutationFn: async (student: Student) => {
      const { data } = await api.POST('/api/v1/students/{student_id}/archive', {
        params: { path: { student_id: student.id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      toast.success('Student archived.')
      setArchiveTarget(null)
      setArchiveError(null)
    },
    onError: (error) => {
      setArchiveError(getErrorMessage(error))
    },
  })

  const hasFilters = search !== '' || status !== ''

  const columns: DataTableColumn<Student>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (student) => (
        <span className="font-medium">{student.admission_number}</span>
      ),
    },
    {
      key: 'name',
      header: 'Name',
      cell: (student) => (
        <Link
          to={`/app/students/${student.id}`}
          className="font-medium text-primary hover:underline"
        >
          {personName(student.person)}
        </Link>
      ),
    },
    {
      key: 'admission_date',
      header: 'Admitted',
      cell: (student) => formatDate(student.admission_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (student) => <RecordStatusBadge status={student.status} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (student) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/app/students/${student.id}`}>View</Link>
          </Button>
          {canUpdate ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Edit ${personName(student.person)}`}
              onClick={() => setDialog({ mode: 'edit', student })}
            >
              <Pencil aria-hidden="true" />
            </Button>
          ) : null}
          {canArchive && student.status !== 'ARCHIVED' ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setArchiveError(null)
                setArchiveTarget(student)
              }}
            >
              Archive
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Students"
        description="Student records, admissions and profiles."
      />

      <Card>
        <CardHeader>
          <CardTitle>Student records</CardTitle>
          <CardDescription>
            Search by name or admission number, and filter by status.
          </CardDescription>
          {canCreate ? (
            <CardAction>
              <Button
                type="button"
                size="sm"
                onClick={() => setDialog({ mode: 'create' })}
              >
                <Plus aria-hidden="true" />
                New student
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row">
            <form
              className="flex flex-1 gap-2"
              onSubmit={(event) => {
                event.preventDefault()
                setSearch(searchInput.trim())
                setPage(1)
              }}
            >
              <Input
                aria-label="Search students"
                placeholder="Search by name or admission number"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
              <Button type="submit" variant="outline">
                Search
              </Button>
            </form>
            <Select
              aria-label="Filter by status"
              className="sm:w-48"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value)
                setPage(1)
              }}
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            {hasFilters ? (
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setSearchInput('')
                  setSearch('')
                  setStatus('')
                  setPage(1)
                }}
              >
                Clear filters
              </Button>
            ) : null}
          </div>

          <DataTable
            columns={columns}
            rows={students}
            getRowId={(student) => student.id}
            isLoading={studentsQuery.isLoading}
            error={studentsQuery.error ? getErrorMessage(studentsQuery.error) : null}
            emptyMessage={
              hasFilters ? 'No students match these filters.' : 'No students yet.'
            }
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {dialog ? (
        <StudentFormDialog
          key={dialog.mode === 'edit' ? dialog.student.id : 'new'}
          student={dialog.mode === 'edit' ? dialog.student : undefined}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={archiveTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setArchiveTarget(null)
            setArchiveError(null)
          }
        }}
        title="Archive student"
        description={
          archiveTarget
            ? `Archive ${personName(archiveTarget.person)} (${archiveTarget.admission_number})? The record and its number are kept.`
            : ''
        }
        confirmLabel="Archive"
        onConfirm={() => {
          if (archiveTarget) {
            archiveMutation.mutate(archiveTarget)
          }
        }}
        isPending={archiveMutation.isPending}
        error={archiveError}
      />
    </div>
  )
}

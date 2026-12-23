import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PageHeader } from '@/components/page-header'
import {
  DataTable,
  type SharedDataTableColumn,
} from '@/components/shared/DataTable'
import { RowActions } from '@/components/shared/RowActions'
import { StatusBadge } from '@/components/shared/StatusBadge'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'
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
  const navigate = useNavigate()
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

  const columns: SharedDataTableColumn<Student>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      render: (student) => (
        <span className="font-medium text-slate-900">{student.admission_number}</span>
      ),
    },
    {
      key: 'name',
      header: 'Name',
      render: (student) => (
        <Link
          to={`/app/students/${student.id}`}
          className="font-medium text-brand-blue underline-offset-4 hover:underline"
        >
          {personName(student.person)}
        </Link>
      ),
    },
    {
      key: 'admission_date',
      header: 'Admitted',
      render: (student) => formatDate(student.admission_date),
    },
    {
      key: 'status',
      header: 'Status',
      render: (student) => (
        <StatusBadge
          status={student.status}
          label={student.status.charAt(0) + student.status.slice(1).toLowerCase()}
        />
      ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      align: 'right',
      render: (student) => (
        <div className="flex items-center justify-end gap-1.5">
          {canArchive && student.status !== 'ARCHIVED' ? (
            <button
              type="button"
              onClick={() => {
                setArchiveError(null)
                setArchiveTarget(student)
              }}
              className="h-7 rounded-md border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50"
            >
              Archive
            </button>
          ) : null}
          <RowActions
            onView={() => navigate(`/app/students/${student.id}`)}
            onEdit={canUpdate ? () => setDialog({ mode: 'edit', student }) : undefined}
            viewLabel={`View ${personName(student.person)}`}
            editLabel={`Edit ${personName(student.person)}`}
          />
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

      <DataTable
        columns={columns}
        data={students}
        getRowId={(student) => student.id}
        isLoading={studentsQuery.isLoading}
        error={studentsQuery.error ? getErrorMessage(studentsQuery.error) : null}
        searchPlaceholder="Search by name or admission number"
        searchValue={searchInput}
        onSearchChange={setSearchInput}
        onSearchSubmit={(value) => {
          setSearch(value)
          setPage(1)
        }}
        filters={[
          {
            key: 'status',
            label: 'All statuses',
            options: STATUS_OPTIONS.filter((option) => option.value !== ''),
            value: status,
            onChange: (value) => {
              setStatus(value)
              setPage(1)
            },
          },
        ]}
        extraFilterButton={
          hasFilters
            ? {
                label: 'Clear filters',
                onClick: () => {
                  setSearchInput('')
                  setSearch('')
                  setStatus('')
                  setPage(1)
                },
              }
            : undefined
        }
        primaryAction={
          canCreate
            ? {
                label: 'New student',
                icon: Plus,
                onClick: () => setDialog({ mode: 'create' }),
              }
            : undefined
        }
        pagination={{
          totalItems: total,
          page,
          pageSize: PAGE_SIZE,
          totalPages: pageCount,
          onPageChange: setPage,
          itemLabel: 'students',
        }}
        emptyMessage={
          hasFilters ? 'No students match these filters.' : 'No students yet.'
        }
      />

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

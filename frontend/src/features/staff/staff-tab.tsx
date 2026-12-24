import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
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
import { personName } from '@/features/people/person-form'
import { RecordStatusBadge } from '@/features/people/record-status-badge'
import { formatEnumLabel } from '@/lib/format'

import { StaffFormDialog } from './staff-form-dialog'

type Staff = components['schemas']['StaffResponse']

export function StaffTab({ canManage }: { canManage: boolean }) {
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [employmentStatus, setEmploymentStatus] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; staff: Staff } | null
  >(null)

  const departmentsQuery = useQuery({
    queryKey: ['departments'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/departments')
      return data ?? []
    },
  })
  const departments = departmentsQuery.data ?? []

  const staffQuery = useQuery({
    queryKey: ['staff', { search, departmentId, employmentStatus, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/staff', {
        params: {
          query: {
            search: search || undefined,
            department_id: departmentId || undefined,
            employment_status: employmentStatus || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const staff = staffQuery.data?.items ?? []
  const pageCount = pageCountOf(staffQuery.data?.total ?? 0)

  const hasFilters = search !== '' || departmentId !== '' || employmentStatus !== ''

  const columns: DataTableColumn<Staff>[] = [
    {
      key: 'employee_number',
      header: 'Employee no.',
      cell: (member) => <span className="font-medium">{member.employee_number}</span>,
    },
    {
      key: 'name',
      header: 'Name',
      cell: (member) => (
        <Link
          to={`/app/staff/${member.id}`}
          className="font-medium text-primary hover:underline"
        >
          {personName(member.person)}
        </Link>
      ),
    },
    {
      key: 'department',
      header: 'Department',
      cell: (member) => member.department?.name ?? '—',
    },
    {
      key: 'job_title',
      header: 'Job title',
      cell: (member) => member.job_title,
    },
    {
      key: 'employment_type',
      header: 'Type',
      cell: (member) => formatEnumLabel(member.employment_type),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (member) => <RecordStatusBadge status={member.employment_status} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (member) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/app/staff/${member.id}`}>View</Link>
          </Button>
          {canManage ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Edit ${personName(member.person)}`}
              onClick={() => setDialog({ mode: 'edit', staff: member })}
            >
              <Pencil aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Staff records</CardTitle>
        <CardDescription>
          Search by name or employee number, and filter by department or status.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New staff member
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
              aria-label="Search staff"
              placeholder="Search by name or employee number"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <Button type="submit" variant="outline">
              Search
            </Button>
          </form>
          <Select
            aria-label="Filter by department"
            className="sm:w-48"
            value={departmentId}
            onChange={(event) => {
              setDepartmentId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All departments</option>
            {departments.map((department) => (
              <option key={department.id} value={department.id}>
                {department.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by employment status"
            className="sm:w-44"
            value={employmentStatus}
            onChange={(event) => {
              setEmploymentStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="ON_LEAVE">On leave</option>
            <option value="SUSPENDED">Suspended</option>
            <option value="TERMINATED">Terminated</option>
          </Select>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setSearchInput('')
                setSearch('')
                setDepartmentId('')
                setEmploymentStatus('')
                setPage(1)
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <DataTable
          columns={columns}
          rows={staff}
          getRowId={(member) => member.id}
          isLoading={staffQuery.isLoading}
          error={staffQuery.error ? getErrorMessage(staffQuery.error) : null}
          emptyMessage={
            hasFilters ? 'No staff match these filters.' : 'No staff records yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {dialog ? (
        <StaffFormDialog
          key={dialog.mode === 'edit' ? dialog.staff.id : 'new'}
          staff={dialog.mode === 'edit' ? dialog.staff : undefined}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

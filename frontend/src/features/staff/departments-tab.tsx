import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { RecordStatusBadge } from '@/features/people/record-status-badge'

import { DepartmentFormDialog } from './department-form-dialog'

type Department = components['schemas']['DepartmentResponse']

export function DepartmentsTab({ canManage }: { canManage: boolean }) {
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; department: Department } | null
  >(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const departmentsQuery = useQuery({
    queryKey: ['departments', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/departments', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const departments = departmentsQuery.data?.items ?? []
  const pageCount = pageCountOf(departmentsQuery.data?.total ?? 0)

  const columns: DataTableColumn<Department>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (department) => <span className="font-medium">{department.name}</span>,
    },
    {
      key: 'description',
      header: 'Description',
      cell: (department) => department.description ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (department) => (
        <RecordStatusBadge status={department.is_active ? 'ACTIVE' : 'INACTIVE'} />
      ),
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (department) => (
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={`Edit ${department.name}`}
          onClick={() => setDialog({ mode: 'edit', department })}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Departments</CardTitle>
        <CardDescription>Group staff records by department.</CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New department
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by name or description"
          ariaLabel="Search departments"
        />
        <DataTable
          columns={columns}
          rows={departments}
          getRowId={(department) => department.id}
          isLoading={departmentsQuery.isLoading}
          error={
            departmentsQuery.error ? getErrorMessage(departmentsQuery.error) : null
          }
          emptyMessage={
            search ? 'No departments match this search.' : 'No departments yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {dialog ? (
        <DepartmentFormDialog
          key={dialog.mode === 'edit' ? dialog.department.id : 'new'}
          department={dialog.mode === 'edit' ? dialog.department : undefined}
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

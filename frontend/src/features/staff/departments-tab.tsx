import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'

import { api, getErrorMessage } from '@/api/client'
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
import { RecordStatusBadge } from '@/features/people/record-status-badge'

import { DepartmentFormDialog } from './department-form-dialog'

type Department = components['schemas']['DepartmentResponse']

export function DepartmentsTab({ canManage }: { canManage: boolean }) {
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; department: Department } | null
  >(null)

  const departmentsQuery = useQuery({
    queryKey: ['departments'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/departments')
      return data ?? []
    },
  })
  const departments = departmentsQuery.data ?? []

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
      <CardContent>
        <DataTable
          columns={columns}
          rows={departments}
          getRowId={(department) => department.id}
          isLoading={departmentsQuery.isLoading}
          error={
            departmentsQuery.error ? getErrorMessage(departmentsQuery.error) : null
          }
          emptyMessage="No departments yet."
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

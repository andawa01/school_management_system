import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'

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
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime } from '@/lib/format'

import { ActiveStatusBadge } from './finance-badges'
import { FeeCategoryFormDialog } from './fee-dialogs'

type FeeCategory = components['schemas']['FeeCategoryResponse']

export function FeeCategoriesPanel() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('finance.fees.manage') ?? false
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<FeeCategory | null>(null)

  const categoriesQuery = useQuery({
    queryKey: ['finance', 'fee-categories'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/fee-categories')
      return data ?? []
    },
  })
  const categories = categoriesQuery.data ?? []

  const columns: DataTableColumn<FeeCategory>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (category) => <span className="font-medium">{category.name}</span>,
    },
    {
      key: 'description',
      header: 'Description',
      cell: (category) => category.description ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (category) => <ActiveStatusBadge active={category.is_active} />,
    },
    {
      key: 'updated',
      header: 'Updated',
      cell: (category) => formatDateTime(category.updated_at),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (category) =>
        canManage ? (
          <Button variant="outline" size="sm" onClick={() => setEditing(category)}>
            Edit
          </Button>
        ) : null,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Fee categories</CardTitle>
        <CardDescription>
          Group fee structure items by type, such as tuition, transport or meals.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New category
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={categories}
          getRowId={(category) => category.id}
          isLoading={categoriesQuery.isLoading}
          error={categoriesQuery.error ? getErrorMessage(categoriesQuery.error) : null}
          emptyMessage="No fee categories yet. Create one to start building fee structures."
        />
      </CardContent>

      {createOpen ? (
        <FeeCategoryFormDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
      {editing ? (
        <FeeCategoryFormDialog
          category={editing}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditing(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

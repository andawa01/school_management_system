import { useState } from 'react'
import { Plus } from 'lucide-react'

import { getErrorMessage } from '@/api/client'
import { pageCountOf } from '@/api/pagination'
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
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime } from '@/lib/format'

import { ActiveStatusBadge } from './finance-badges'
import { usePagedFeeCategories } from './finance-paged-lookups'
import { FeeCategoryFormDialog } from './fee-dialogs'

type FeeCategory = components['schemas']['FeeCategoryResponse']

export function FeeCategoriesPanel() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('finance.fees.manage') ?? false
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<FeeCategory | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const categoriesQuery = usePagedFeeCategories({ search, page })
  const categories = categoriesQuery.data?.items ?? []
  const pageCount = pageCountOf(categoriesQuery.data?.total ?? 0)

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
      <CardContent className="space-y-4">
        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by name or description"
          ariaLabel="Search fee categories"
        />
        <DataTable
          columns={columns}
          rows={categories}
          getRowId={(category) => category.id}
          isLoading={categoriesQuery.isLoading}
          error={categoriesQuery.error ? getErrorMessage(categoriesQuery.error) : null}
          emptyMessage="No fee categories yet. Create one to start building fee structures."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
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

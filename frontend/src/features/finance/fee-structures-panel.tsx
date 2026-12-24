import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { pageCountOf } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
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
import { formatDate } from '@/lib/format'

import { ActiveStatusBadge } from './finance-badges'
import { FeeStructureFormDialog, FeeStructureItemFormDialog } from './fee-dialogs'
import {
  useCurrency,
  useFeeCategories,
  useGradeLevels,
  useYearTerms,
} from './finance-lookups'
import { usePagedFeeStructures } from './finance-paged-lookups'
import { formatMoney } from './finance-rules'

type AcademicYear = components['schemas']['AcademicYearResponse']
type FeeStructure = components['schemas']['FeeStructureResponse']
type FeeStructureItem = components['schemas']['FeeStructureItemResponse']

interface ItemDialogState {
  structureId: string
  item?: FeeStructureItem
}

interface DeleteItemState {
  structureId: string
  item: FeeStructureItem
}

export function FeeStructuresPanel({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('finance.fees.manage') ?? false
  const currency = useCurrency()
  const queryClient = useQueryClient()

  const [createOpen, setCreateOpen] = useState(false)
  const [editingStructure, setEditingStructure] = useState<FeeStructure | null>(null)
  const [selectedId, setSelectedId] = useState('')
  const [itemDialog, setItemDialog] = useState<ItemDialogState | null>(null)
  const [deleteItem, setDeleteItem] = useState<DeleteItemState | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const structuresQuery = usePagedFeeStructures({ yearId: year.id, search, page })
  const categoriesQuery = useFeeCategories()
  const termsQuery = useYearTerms(year.id)
  const gradesQuery = useGradeLevels()

  const structures = structuresQuery.data?.items ?? []
  const pageCount = pageCountOf(structuresQuery.data?.total ?? 0)
  const categories = categoriesQuery.data ?? []
  const terms = termsQuery.data ?? []
  const grades = gradesQuery.data ?? []
  const selected = structures.find((item) => item.id === selectedId) ?? null

  const gradeName = (gradeId: string) =>
    grades.find((grade) => grade.id === gradeId)?.name ?? 'Unknown grade'

  const categoryName = (categoryId: string) =>
    categories.find((category) => category.id === categoryId)?.name ??
    'Unknown category'

  const termName = (termId: string | null) => {
    if (!termId) {
      return 'Whole year'
    }
    const term = terms.find((row) => row.id === termId)
    return term ? `Term ${term.term_number} · ${term.name}` : 'Unknown term'
  }

  const deleteMutation = useMutation({
    mutationFn: async ({ structureId, item }: DeleteItemState) => {
      await api.DELETE('/api/v1/fee-structures/{structure_id}/items/{item_id}', {
        params: { path: { structure_id: structureId, item_id: item.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Fee item deleted.')
      setDeleteItem(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const structureColumns: DataTableColumn<FeeStructure>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (structure) => <span className="font-medium">{structure.name}</span>,
    },
    {
      key: 'grade',
      header: 'Grade level',
      cell: (structure) => gradeName(structure.grade_level_id),
    },
    {
      key: 'description',
      header: 'Description',
      cell: (structure) => structure.description ?? '—',
    },
    {
      key: 'items',
      header: 'Items',
      cell: (structure) => structure.items.length,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (structure) => <ActiveStatusBadge active={structure.is_active} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (structure) => (
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setSelectedId(structure.id)}
          >
            {selectedId === structure.id ? 'Viewing items' : 'Manage items'}
          </Button>
          {canManage ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setEditingStructure(structure)}
            >
              Edit
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  const itemColumns: DataTableColumn<FeeStructureItem>[] = [
    {
      key: 'category',
      header: 'Category',
      cell: (item) => categoryName(item.fee_category_id),
    },
    {
      key: 'term',
      header: 'Term',
      cell: (item) => termName(item.academic_term_id),
    },
    {
      key: 'description',
      header: 'Description',
      cell: (item) => <span className="font-medium">{item.description}</span>,
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (item) => formatMoney(item.amount, currency),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (item) =>
        canManage && selected ? (
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setItemDialog({ structureId: selected.id, item })}
            >
              Edit
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setDeleteError(null)
                setDeleteItem({ structureId: selected.id, item })
              }}
            >
              Delete
            </Button>
          </div>
        ) : null,
    },
  ]

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Fee structures · {year.name}</CardTitle>
          <CardDescription>
            Each structure sets the charges for one grade level. Generate an invoice
            from an active structure that has items for the invoice term.
          </CardDescription>
          {canManage ? (
            <CardAction>
              <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus aria-hidden="true" />
                New structure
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
            ariaLabel="Search fee structures"
          />
          <DataTable
            columns={structureColumns}
            rows={structures}
            getRowId={(structure) => structure.id}
            isLoading={
              structuresQuery.isLoading ||
              gradesQuery.isLoading ||
              categoriesQuery.isLoading
            }
            error={
              structuresQuery.error
                ? getErrorMessage(structuresQuery.error)
                : gradesQuery.error
                  ? getErrorMessage(gradesQuery.error)
                  : null
            }
            emptyMessage={`No fee structures for ${year.name} yet.`}
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {selected ? (
        <Card>
          <CardHeader>
            <CardTitle>Items · {selected.name}</CardTitle>
            <CardDescription>
              {gradeName(selected.grade_level_id)} · Created{' '}
              {formatDate(selected.created_at.slice(0, 10))}
            </CardDescription>
            {canManage ? (
              <CardAction>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setItemDialog({ structureId: selected.id })}
                >
                  <Plus aria-hidden="true" />
                  Add item
                </Button>
              </CardAction>
            ) : null}
          </CardHeader>
          <CardContent>
            <DataTable
              columns={itemColumns}
              rows={selected.items}
              getRowId={(item) => item.id}
              isLoading={categoriesQuery.isLoading || termsQuery.isLoading}
              error={
                paramsError(termsQuery.error) ?? paramsError(categoriesQuery.error)
              }
              emptyMessage="No items yet. Add a charge to use this structure for invoices."
            />
          </CardContent>
        </Card>
      ) : null}

      {createOpen ? (
        <FeeStructureFormDialog
          year={year}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
      {editingStructure ? (
        <FeeStructureFormDialog
          year={year}
          structure={editingStructure}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditingStructure(null)
            }
          }}
        />
      ) : null}
      {itemDialog ? (
        <FeeStructureItemFormDialog
          year={year}
          structureId={itemDialog.structureId}
          item={itemDialog.item}
          open
          onOpenChange={(open) => {
            if (!open) {
              setItemDialog(null)
            }
          }}
        />
      ) : null}
      <ConfirmDialog
        open={Boolean(deleteItem)}
        onOpenChange={(open) => {
          if (!open) {
            setDeleteItem(null)
            setDeleteError(null)
          }
        }}
        title="Delete fee item"
        description={
          deleteItem
            ? `Delete "${deleteItem.item.description}"? Invoices already generated keep their own lines.`
            : ''
        }
        confirmLabel="Delete"
        onConfirm={() => {
          if (deleteItem) {
            deleteMutation.mutate(deleteItem)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </div>
  )
}

function paramsError(error: unknown): string | null {
  return error ? getErrorMessage(error) : null
}

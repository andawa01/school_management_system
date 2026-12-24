import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/features/auth/use-auth'

import { requiredPositiveInt } from './form-rules'

type GradeLevel = components['schemas']['GradeLevelResponse']

const gradeSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a grade name.')
    .max(50, 'Use 50 characters or fewer.'),
  code: z
    .string()
    .trim()
    .min(1, 'Enter a grade code.')
    .max(20, 'Use 20 characters or fewer.'),
  sequence: requiredPositiveInt,
  is_active: z.boolean(),
})

type GradeValues = z.infer<typeof gradeSchema>

function ActiveBadge({ active }: { active: boolean }) {
  return (
    <Badge
      variant="outline"
      className={
        active
          ? 'border-transparent bg-emerald-100 text-emerald-700'
          : 'border-transparent bg-slate-200 text-slate-600'
      }
    >
      {active ? 'Active' : 'Inactive'}
    </Badge>
  )
}

function GradeLevelDialog({
  grade,
  defaultSequence,
  open,
  onOpenChange,
}: {
  grade?: GradeLevel
  defaultSequence: number
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<GradeValues>({
    resolver: zodResolver(gradeSchema),
    defaultValues: {
      name: grade?.name ?? '',
      code: grade?.code ?? '',
      sequence: String(grade?.sequence ?? defaultSequence),
      is_active: grade?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: GradeValues) => {
      const body = {
        name: values.name,
        code: values.code,
        sequence: Number(values.sequence),
        is_active: values.is_active,
      }
      if (grade) {
        const { data } = await api.PATCH('/api/v1/grade-levels/{grade_id}', {
          params: { path: { grade_id: grade.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/grade-levels', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'grade-levels'] })
      toast.success(grade ? 'Grade level updated.' : 'Grade level created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{grade ? 'Edit grade level' : 'New grade level'}</DialogTitle>
          <DialogDescription>
            Grade levels are reused across academic years. Codes and sequence numbers
            must be unique.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Name"
            htmlFor="grade-name"
            error={errors.name?.message}
            required
          >
            <Input
              id="grade-name"
              placeholder="Grade 1"
              autoFocus
              {...register('name')}
            />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Code"
              htmlFor="grade-code"
              error={errors.code?.message}
              hint="For example G1."
              required
            >
              <Input id="grade-code" {...register('code')} />
            </FormField>
            <FormField
              label="Sequence"
              htmlFor="grade-sequence"
              error={errors.sequence?.message}
              hint="Teaching order, starting at 1."
              required
            >
              <Input
                id="grade-sequence"
                type="number"
                min={1}
                inputMode="numeric"
                {...register('sequence')}
              />
            </FormField>
          </div>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="grade-is-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="grade-is-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Inactive grade levels stay on record but should not be used for new
                classes.
              </p>
            </div>
          </div>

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
              {grade ? 'Save changes' : 'Create grade'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function GradeLevelsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; grade: GradeLevel } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<GradeLevel | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const gradesQuery = useQuery({
    queryKey: ['academics', 'grade-levels', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/grade-levels', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const grades = gradesQuery.data?.items ?? []
  const pageCount = pageCountOf(gradesQuery.data?.total ?? 0)

  const nextSequence = Math.max(0, ...grades.map((grade) => grade.sequence)) + 1

  const deleteMutation = useMutation({
    mutationFn: async (grade: GradeLevel) => {
      await api.DELETE('/api/v1/grade-levels/{grade_id}', {
        params: { path: { grade_id: grade.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'grade-levels'] })
      toast.success('Grade level deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<GradeLevel>[] = [
    { key: 'sequence', header: 'Order', cell: (grade) => grade.sequence },
    {
      key: 'name',
      header: 'Name',
      cell: (grade) => <span className="font-medium">{grade.name}</span>,
    },
    { key: 'code', header: 'Code', cell: (grade) => grade.code },
    {
      key: 'status',
      header: 'Status',
      cell: (grade) => <ActiveBadge active={grade.is_active} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (grade) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit ${grade.name}`}
            onClick={() => setDialog({ mode: 'edit', grade })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${grade.name}`}
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(grade)
            }}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </div>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Grade levels</CardTitle>
        <CardDescription>
          Define the teaching levels of the school, in order.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New grade level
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
          placeholder="Search by name or code"
          ariaLabel="Search grade levels"
        />
        <DataTable
          columns={columns}
          rows={grades}
          getRowId={(grade) => grade.id}
          isLoading={gradesQuery.isLoading}
          error={gradesQuery.error ? getErrorMessage(gradesQuery.error) : null}
          emptyMessage={
            search ? 'No grade levels match this search.' : 'No grade levels yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
        {!canManage ? (
          <p className="mt-3 text-xs text-muted-foreground">
            Read-only: the settings.manage permission is required to change academic
            structure.
          </p>
        ) : null}
      </CardContent>

      {dialog ? (
        <GradeLevelDialog
          key={dialog.mode === 'edit' ? dialog.grade.id : 'new'}
          grade={dialog.mode === 'edit' ? dialog.grade : undefined}
          defaultSequence={nextSequence}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setDeleteTarget(null)
            setDeleteError(null)
          }
        }}
        title="Delete grade level"
        description={
          deleteTarget
            ? `Delete "${deleteTarget.name}"? Grade levels with class sections cannot be deleted. This cannot be undone.`
            : ''
        }
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </Card>
  )
}

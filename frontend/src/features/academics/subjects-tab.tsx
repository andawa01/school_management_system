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
import { Textarea } from '@/components/ui/textarea'
import { useAuth } from '@/features/auth/use-auth'

type Subject = components['schemas']['SubjectResponse']

const subjectSchema = z.object({
  code: z
    .string()
    .trim()
    .min(1, 'Enter a subject code.')
    .max(20, 'Use 20 characters or fewer.'),
  name: z
    .string()
    .trim()
    .min(1, 'Enter a subject name.')
    .max(100, 'Use 100 characters or fewer.'),
  description: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  is_active: z.boolean(),
})

type SubjectValues = z.infer<typeof subjectSchema>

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

function SubjectDialog({
  subject,
  open,
  onOpenChange,
}: {
  subject?: Subject
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SubjectValues>({
    resolver: zodResolver(subjectSchema),
    defaultValues: {
      code: subject?.code ?? '',
      name: subject?.name ?? '',
      description: subject?.description ?? '',
      is_active: subject?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: SubjectValues) => {
      const body = {
        code: values.code,
        name: values.name,
        description: values.description === '' ? null : values.description,
        is_active: values.is_active,
      }
      if (subject) {
        const { data } = await api.PATCH('/api/v1/subjects/{subject_id}', {
          params: { path: { subject_id: subject.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/subjects', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'subjects'] })
      toast.success(subject ? 'Subject updated.' : 'Subject created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{subject ? 'Edit subject' : 'New subject'}</DialogTitle>
          <DialogDescription>
            Subjects are shared by every class and academic year.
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

          <div className="grid gap-4 sm:grid-cols-3">
            <FormField
              label="Code"
              htmlFor="subject-code"
              error={errors.code?.message}
              hint="For example MATH."
              required
            >
              <Input id="subject-code" autoFocus {...register('code')} />
            </FormField>
            <FormField
              label="Name"
              htmlFor="subject-name"
              error={errors.name?.message}
              required
              className="sm:col-span-2"
            >
              <Input
                id="subject-name"
                placeholder="Mathematics"
                {...register('name')}
              />
            </FormField>
          </div>

          <FormField
            label="Description"
            htmlFor="subject-description"
            error={errors.description?.message}
            hint="Optional."
          >
            <Textarea id="subject-description" rows={3} {...register('description')} />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="subject-is-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="subject-is-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Inactive subjects stay on record but should not be assigned to new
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
              {subject ? 'Save changes' : 'Create subject'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function SubjectsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; subject: Subject } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<Subject | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const subjectsQuery = useQuery({
    queryKey: ['academics', 'subjects', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/subjects', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const subjects = subjectsQuery.data?.items ?? []
  const pageCount = pageCountOf(subjectsQuery.data?.total ?? 0)

  const deleteMutation = useMutation({
    mutationFn: async (subject: Subject) => {
      await api.DELETE('/api/v1/subjects/{subject_id}', {
        params: { path: { subject_id: subject.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'subjects'] })
      toast.success('Subject deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<Subject>[] = [
    { key: 'code', header: 'Code', cell: (subject) => subject.code },
    {
      key: 'name',
      header: 'Name',
      cell: (subject) => <span className="font-medium">{subject.name}</span>,
    },
    {
      key: 'description',
      header: 'Description',
      cell: (subject) => (
        <span className="line-clamp-2 max-w-md text-muted-foreground">
          {subject.description || '—'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (subject) => <ActiveBadge active={subject.is_active} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (subject) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit ${subject.name}`}
            onClick={() => setDialog({ mode: 'edit', subject })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${subject.name}`}
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(subject)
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
        <CardTitle>Subjects</CardTitle>
        <CardDescription>Manage the subjects taught at the school.</CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New subject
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
          placeholder="Search by code, name or description"
          ariaLabel="Search subjects"
        />
        <DataTable
          columns={columns}
          rows={subjects}
          getRowId={(subject) => subject.id}
          isLoading={subjectsQuery.isLoading}
          error={subjectsQuery.error ? getErrorMessage(subjectsQuery.error) : null}
          emptyMessage={
            search ? 'No subjects match this search.' : 'No subjects yet.'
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
        <SubjectDialog
          key={dialog.mode === 'edit' ? dialog.subject.id : 'new'}
          subject={dialog.mode === 'edit' ? dialog.subject : undefined}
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
        title="Delete subject"
        description={
          deleteTarget ? `Delete "${deleteTarget.name}"? This cannot be undone.` : ''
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

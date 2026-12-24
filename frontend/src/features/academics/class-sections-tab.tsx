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
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'

import { optionalPositiveInt } from './form-rules'

type ClassSection = components['schemas']['ClassSectionResponse']
type GradeLevel = components['schemas']['GradeLevelResponse']

const sectionSchema = z.object({
  grade_level_id: z.string().min(1, 'Choose a grade level.'),
  code: z
    .string()
    .trim()
    .min(1, 'Enter a section code.')
    .max(20, 'Use 20 characters or fewer.'),
  name: z
    .string()
    .trim()
    .min(1, 'Enter a section name.')
    .max(50, 'Use 50 characters or fewer.'),
  capacity: optionalPositiveInt,
  is_active: z.boolean(),
})

type SectionValues = z.infer<typeof sectionSchema>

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

function ClassSectionDialog({
  section,
  grades,
  defaultGradeId,
  open,
  onOpenChange,
}: {
  section?: ClassSection
  grades: GradeLevel[]
  defaultGradeId: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SectionValues>({
    resolver: zodResolver(sectionSchema),
    defaultValues: {
      grade_level_id: section?.grade_level_id ?? defaultGradeId,
      code: section?.code ?? '',
      name: section?.name ?? '',
      capacity: section?.capacity != null ? String(section.capacity) : '',
      is_active: section?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: SectionValues) => {
      const body = {
        grade_level_id: values.grade_level_id,
        code: values.code,
        name: values.name,
        capacity: values.capacity === '' ? null : Number(values.capacity),
        is_active: values.is_active,
      }
      if (section) {
        const { data } = await api.PATCH('/api/v1/class-sections/{section_id}', {
          params: { path: { section_id: section.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/class-sections', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['academics', 'class-sections'],
      })
      toast.success(section ? 'Class section updated.' : 'Class section created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {section ? 'Edit class section' : 'New class section'}
          </DialogTitle>
          <DialogDescription>
            Class sections are reusable across academic years. They do not belong to a
            single year.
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
            label="Grade level"
            htmlFor="section-grade-level"
            error={errors.grade_level_id?.message}
            required
          >
            <Select id="section-grade-level" {...register('grade_level_id')}>
              <option value="">Choose a grade level</option>
              {grades.map((grade) => (
                <option key={grade.id} value={grade.id}>
                  {grade.name}
                </option>
              ))}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Code"
              htmlFor="section-code"
              error={errors.code?.message}
              hint="For example A."
              required
            >
              <Input id="section-code" autoFocus {...register('code')} />
            </FormField>
            <FormField
              label="Name"
              htmlFor="section-name"
              error={errors.name?.message}
              required
            >
              <Input id="section-name" placeholder="Grade 1 A" {...register('name')} />
            </FormField>
          </div>

          <FormField
            label="Capacity"
            htmlFor="section-capacity"
            error={errors.capacity?.message}
            hint="Optional. Leave blank if there is no set limit."
          >
            <Input
              id="section-capacity"
              type="number"
              min={1}
              inputMode="numeric"
              {...register('capacity')}
            />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="section-is-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="section-is-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Inactive class sections stay on record but should not be used for new
                placements.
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
              {section ? 'Save changes' : 'Create section'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ClassSectionsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [gradeFilter, setGradeFilter] = useState('all')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; section: ClassSection } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<ClassSection | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const gradesQuery = useQuery({
    queryKey: ['academics', 'grade-levels'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grade-levels')
      return data ?? []
    },
  })
  const grades = gradesQuery.data ?? []

  const sectionsQuery = useQuery({
    queryKey: ['academics', 'class-sections', { gradeFilter, search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/class-sections', {
        params: {
          query: {
            grade_level_id: gradeFilter === 'all' ? undefined : gradeFilter,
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
  const sections = sectionsQuery.data?.items ?? []
  const pageCount = pageCountOf(sectionsQuery.data?.total ?? 0)

  const gradeNames = new Map(grades.map((grade) => [grade.id, grade.name]))

  const deleteMutation = useMutation({
    mutationFn: async (section: ClassSection) => {
      await api.DELETE('/api/v1/class-sections/{section_id}', {
        params: { path: { section_id: section.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['academics', 'class-sections'],
      })
      toast.success('Class section deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<ClassSection>[] = [
    {
      key: 'grade',
      header: 'Grade level',
      cell: (section) => gradeNames.get(section.grade_level_id) ?? 'Unknown grade',
    },
    { key: 'code', header: 'Code', cell: (section) => section.code },
    {
      key: 'name',
      header: 'Name',
      cell: (section) => <span className="font-medium">{section.name}</span>,
    },
    {
      key: 'capacity',
      header: 'Capacity',
      cell: (section) => section.capacity ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (section) => <ActiveBadge active={section.is_active} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (section) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit ${section.name}`}
            onClick={() => setDialog({ mode: 'edit', section })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${section.name}`}
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(section)
            }}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </div>
      ),
    })
  }

  const hasGrades = grades.length > 0
  const defaultGradeId = gradeFilter !== 'all' ? gradeFilter : (grades[0]?.id ?? '')

  return (
    <Card>
      <CardHeader>
        <CardTitle>Class sections</CardTitle>
        <CardDescription>
          Reusable class groups, such as Grade 1 A, that placements use each year.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
              disabled={!hasGrades}
            >
              <Plus aria-hidden="true" />
              New class section
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {!gradesQuery.isLoading && !hasGrades ? (
          <Alert>
            <AlertDescription>
              Add a grade level first before creating class sections.
            </AlertDescription>
          </Alert>
        ) : null}

        {hasGrades ? (
          <div className="flex items-center gap-2">
            <Label htmlFor="section-grade-filter" className="text-muted-foreground">
              Grade level
            </Label>
            <Select
              id="section-grade-filter"
              value={gradeFilter}
              onChange={(event) => {
                setGradeFilter(event.target.value)
                setPage(1)
              }}
              className="w-56"
            >
              <option value="all">All grade levels</option>
              {grades.map((grade) => (
                <option key={grade.id} value={grade.id}>
                  {grade.name}
                </option>
              ))}
            </Select>
          </div>
        ) : null}

        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by code or name"
          ariaLabel="Search class sections"
        />

        <DataTable
          columns={columns}
          rows={sections}
          getRowId={(section) => section.id}
          isLoading={sectionsQuery.isLoading || gradesQuery.isLoading}
          error={sectionsQuery.error ? getErrorMessage(sectionsQuery.error) : null}
          emptyMessage={
            search || gradeFilter !== 'all'
              ? 'No class sections match these filters.'
              : 'No class sections yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
        {!canManage ? (
          <p className="text-xs text-muted-foreground">
            Read-only: the settings.manage permission is required to change academic
            structure.
          </p>
        ) : null}
      </CardContent>

      {dialog ? (
        <ClassSectionDialog
          key={dialog.mode === 'edit' ? dialog.section.id : 'new'}
          section={dialog.mode === 'edit' ? dialog.section : undefined}
          grades={grades}
          defaultGradeId={defaultGradeId}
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
        title="Delete class section"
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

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
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useAuth } from '@/features/auth/use-auth'

import { GradingScaleStatusBadge } from './assessment-badges'

type GradingScale = components['schemas']['GradingScaleResponse']
type GradingScaleLevel = components['schemas']['GradingScaleLevelResponse']
type ScaleStatus = '' | 'DRAFT' | 'ACTIVE' | 'ARCHIVED'

const WHOLE_NUMBER = /^\d+$/

const scaleSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a name.')
    .max(100, 'Use 100 characters or fewer.'),
  version: z
    .string()
    .trim()
    .regex(WHOLE_NUMBER, 'Use a whole number.')
    .refine((value) => Number(value) >= 1, 'The version must be 1 or higher.'),
  status: z.enum(['DRAFT', 'ACTIVE', 'ARCHIVED']),
})

type ScaleValues = z.infer<typeof scaleSchema>

function ScaleDialog({
  scale,
  open,
  onOpenChange,
}: {
  scale?: GradingScale
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ScaleValues>({
    resolver: zodResolver(scaleSchema),
    defaultValues: {
      name: scale?.name ?? '',
      version: scale ? String(scale.version) : '1',
      status: (scale?.status as ScaleValues['status']) ?? 'DRAFT',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: ScaleValues) => {
      const body = {
        name: values.name,
        version: Number(values.version),
        status: values.status,
      }
      if (scale) {
        const { data } = await api.PATCH('/api/v1/grading-scales/{scale_id}', {
          params: { path: { scale_id: scale.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/grading-scales', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['grading-scales'] })
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      toast.success(scale ? 'Grading scale updated.' : 'Grading scale created.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>
            {scale ? 'Edit grading scale' : 'New grading scale'}
          </DialogTitle>
          <DialogDescription>
            A grading scale has a name and version. Only one version of a scale name can
            be active at a time.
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
            htmlFor="scale-name"
            error={errors.name?.message}
            required
          >
            <Input id="scale-name" autoFocus {...register('name')} />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Version"
              htmlFor="scale-version"
              error={errors.version?.message}
              required
            >
              <Input id="scale-version" inputMode="numeric" {...register('version')} />
            </FormField>
            <FormField
              label="Status"
              htmlFor="scale-status"
              error={errors.status?.message}
              required
            >
              <Select id="scale-status" {...register('status')}>
                <option value="DRAFT">Draft</option>
                <option value="ACTIVE">Active</option>
                <option value="ARCHIVED">Archived</option>
              </Select>
            </FormField>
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
              {scale ? 'Save changes' : 'Create scale'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const levelSchema = z
  .object({
    grade: z
      .string()
      .trim()
      .min(1, 'Enter a grade.')
      .max(10, 'Use 10 characters or fewer.'),
    minimum_percentage: z
      .string()
      .trim()
      .regex(WHOLE_NUMBER, 'Use a whole number.')
      .refine((value) => Number(value) <= 100, 'Use a number from 0 to 100.'),
    maximum_percentage: z
      .string()
      .trim()
      .regex(WHOLE_NUMBER, 'Use a whole number.')
      .refine((value) => Number(value) <= 100, 'Use a number from 0 to 100.'),
    points: z.string().trim().regex(WHOLE_NUMBER, 'Use a whole number.'),
    description: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  })
  .refine(
    (values) => Number(values.minimum_percentage) < Number(values.maximum_percentage),
    {
      message: 'The minimum percentage must be lower than the maximum percentage.',
      path: ['maximum_percentage'],
    },
  )

type LevelValues = z.infer<typeof levelSchema>

function LevelDialog({
  scaleId,
  level,
  open,
  onOpenChange,
}: {
  scaleId: string
  level?: GradingScaleLevel
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LevelValues>({
    resolver: zodResolver(levelSchema),
    defaultValues: {
      grade: level?.grade ?? '',
      minimum_percentage: level ? String(level.minimum_percentage) : '',
      maximum_percentage: level ? String(level.maximum_percentage) : '',
      points: level ? String(level.points) : '',
      description: level?.description ?? '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: LevelValues) => {
      const body = {
        minimum_percentage: Number(values.minimum_percentage),
        maximum_percentage: Number(values.maximum_percentage),
        grade: values.grade,
        points: Number(values.points),
        description: values.description || null,
      }
      if (level) {
        const { data } = await api.PATCH(
          '/api/v1/grading-scales/{scale_id}/levels/{level_id}',
          {
            params: { path: { scale_id: scaleId, level_id: level.id } },
            body,
          },
        )
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/grading-scales/{scale_id}/levels', {
        params: { path: { scale_id: scaleId } },
        body,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['grading-scales'] })
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      toast.success(level ? 'Grade range updated.' : 'Grade range added.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{level ? 'Edit grade range' : 'Add grade range'}</DialogTitle>
          <DialogDescription>
            Grades come from the percentage of marks. Ranges must not overlap and must
            stay between 0 and 100 percent.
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
              label="Grade"
              htmlFor="level-grade"
              error={errors.grade?.message}
              required
            >
              <Input id="level-grade" autoFocus maxLength={10} {...register('grade')} />
            </FormField>
            <FormField
              label="Minimum %"
              htmlFor="level-min"
              error={errors.minimum_percentage?.message}
              required
            >
              <Input
                id="level-min"
                inputMode="numeric"
                {...register('minimum_percentage')}
              />
            </FormField>
            <FormField
              label="Maximum %"
              htmlFor="level-max"
              error={errors.maximum_percentage?.message}
              required
            >
              <Input
                id="level-max"
                inputMode="numeric"
                {...register('maximum_percentage')}
              />
            </FormField>
          </div>

          <FormField
            label="Points"
            htmlFor="level-points"
            error={errors.points?.message}
            required
          >
            <Input id="level-points" inputMode="numeric" {...register('points')} />
          </FormField>

          <FormField
            label="Description"
            htmlFor="level-description"
            error={errors.description?.message}
          >
            <Textarea id="level-description" rows={2} {...register('description')} />
          </FormField>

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
              {level ? 'Save changes' : 'Add grade range'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

type DeleteTarget =
  | { type: 'scale'; scale: GradingScale }
  | { type: 'level'; scale: GradingScale; level: GradingScaleLevel }

export function GradingScalesTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [status, setStatus] = useState<ScaleStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState('')
  const [scaleDialog, setScaleDialog] = useState<{ scale?: GradingScale } | null>(null)
  const [levelDialog, setLevelDialog] = useState<{ level?: GradingScaleLevel } | null>(
    null,
  )
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const scalesQuery = useQuery({
    queryKey: ['grading-scales', status, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/grading-scales', {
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
  const scales = scalesQuery.data?.items ?? []
  const pageCount = pageCountOf(scalesQuery.data?.total ?? 0)
  const selectedScale =
    scales.find((scale) => scale.id === selectedId) ?? scales[0] ?? null

  const deleteMutation = useMutation({
    mutationFn: async (target: DeleteTarget) => {
      if (target.type === 'scale') {
        await api.DELETE('/api/v1/grading-scales/{scale_id}', {
          params: { path: { scale_id: target.scale.id } },
        })
        return
      }
      await api.DELETE('/api/v1/grading-scales/{scale_id}/levels/{level_id}', {
        params: { path: { scale_id: target.scale.id, level_id: target.level.id } },
      })
    },
    onSuccess: (_, target) => {
      void queryClient.invalidateQueries({ queryKey: ['grading-scales'] })
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      toast.success(
        target.type === 'scale' ? 'Grading scale deleted.' : 'Grade range deleted.',
      )
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const scaleColumns: DataTableColumn<GradingScale>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (scale) => <span className="font-medium">{scale.name}</span>,
    },
    {
      key: 'version',
      header: 'Version',
      cell: (scale) => `v${scale.version}`,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (scale) => <GradingScaleStatusBadge status={scale.status} />,
    },
    {
      key: 'levels',
      header: 'Grade ranges',
      cell: (scale) => scale.levels.length,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (scale) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setSelectedId(scale.id)}
          >
            Grade ranges
          </Button>
          {canManage ? (
            <>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setScaleDialog({ scale })}
              >
                <Pencil aria-hidden="true" />
                Edit
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setDeleteError(null)
                  setDeleteTarget({ type: 'scale', scale })
                }}
              >
                <Trash2 aria-hidden="true" />
                Delete
              </Button>
            </>
          ) : null}
        </div>
      ),
    },
  ]

  const levelColumns: DataTableColumn<GradingScaleLevel>[] = [
    {
      key: 'grade',
      header: 'Grade',
      cell: (level) => <span className="font-medium">{level.grade}</span>,
    },
    {
      key: 'range',
      header: 'Range',
      cell: (level) => `${level.minimum_percentage}% – ${level.maximum_percentage}%`,
    },
    {
      key: 'points',
      header: 'Points',
      cell: (level) => level.points,
    },
    {
      key: 'description',
      header: 'Description',
      cell: (level) => level.description ?? '—',
    },
  ]

  if (canManage && selectedScale) {
    levelColumns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (level) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setLevelDialog({ level })}
          >
            <Pencil aria-hidden="true" />
            Edit
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget({ type: 'level', scale: selectedScale, level })
            }}
          >
            <Trash2 aria-hidden="true" />
            Delete
          </Button>
        </div>
      ),
    })
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Grading scales</CardTitle>
          <CardDescription>
            Versioned grade ranges turn marks into grades and points. A grading scale
            used by published results cannot be changed.
          </CardDescription>
          {canManage ? (
            <CardAction>
              <Button type="button" size="sm" onClick={() => setScaleDialog({})}>
                <Plus aria-hidden="true" />
                New grading scale
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row">
            <SearchForm
              value={searchInput}
              onChange={setSearchInput}
              onSubmit={() => {
                setSearch(searchInput.trim())
                setPage(1)
              }}
              placeholder="Search by name or description"
              ariaLabel="Search grading scales"
            />
            <Select
              aria-label="Filter by grading scale status"
              className="sm:w-48"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as ScaleStatus)
                setPage(1)
              }}
            >
              <option value="">All statuses</option>
              <option value="DRAFT">Draft</option>
              <option value="ACTIVE">Active</option>
              <option value="ARCHIVED">Archived</option>
            </Select>
          </div>

          {!canManage ? (
            <p className="text-xs text-muted-foreground">
              You can view grading scales. The settings.manage permission is required to
              change them.
            </p>
          ) : null}

          <DataTable
            columns={scaleColumns}
            rows={scales}
            getRowId={(scale) => scale.id}
            isLoading={scalesQuery.isLoading}
            error={scalesQuery.error ? getErrorMessage(scalesQuery.error) : null}
            emptyMessage={
              status || search
                ? 'No grading scales match these filters.'
                : 'No grading scales yet.'
            }
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {selectedScale ? (
        <Card>
          <CardHeader>
            <CardTitle>
              Grade ranges · {selectedScale.name} (v{selectedScale.version})
            </CardTitle>
            <CardDescription>
              Grade ranges must not overlap. Each range must stay between 0% and 100%,
              with the minimum below the maximum.
            </CardDescription>
            {canManage ? (
              <CardAction>
                <Button type="button" size="sm" onClick={() => setLevelDialog({})}>
                  <Plus aria-hidden="true" />
                  Add grade range
                </Button>
              </CardAction>
            ) : null}
          </CardHeader>
          <CardContent>
            <DataTable
              columns={levelColumns}
              rows={[...selectedScale.levels].sort(
                (a, b) => b.minimum_percentage - a.minimum_percentage,
              )}
              getRowId={(level) => level.id}
              emptyMessage="This grading scale has no grade ranges yet."
            />
          </CardContent>
        </Card>
      ) : null}

      {scaleDialog ? (
        <ScaleDialog
          key={scaleDialog.scale?.id ?? 'new'}
          scale={scaleDialog.scale}
          open
          onOpenChange={(open) => {
            if (!open) {
              setScaleDialog(null)
            }
          }}
        />
      ) : null}

      {levelDialog && selectedScale ? (
        <LevelDialog
          key={levelDialog.level?.id ?? 'new'}
          scaleId={selectedScale.id}
          level={levelDialog.level}
          open
          onOpenChange={(open) => {
            if (!open) {
              setLevelDialog(null)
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
        title={
          deleteTarget?.type === 'level' ? 'Delete grade range' : 'Delete grading scale'
        }
        description={
          deleteTarget?.type === 'level'
            ? `Delete grade ${deleteTarget.level.grade} from this grading scale?`
            : deleteTarget
              ? `Delete "${deleteTarget.scale.name}"? Grading scales used by assessments cannot be deleted. This cannot be undone.`
              : ''
        }
        confirmLabel="Delete"
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </div>
  )
}

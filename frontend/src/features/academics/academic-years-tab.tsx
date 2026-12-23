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
import { formatDate } from '@/lib/format'

import { StatusBadge } from './status-badge'

type AcademicYear = components['schemas']['AcademicYearResponse']
type AcademicTerm = components['schemas']['AcademicTermResponse']

const YEAR_STATUSES = ['PLANNED', 'ACTIVE', 'CLOSED'] as const
type YearStatus = (typeof YEAR_STATUSES)[number]

const yearSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, 'Enter a name.')
      .max(50, 'Use 50 characters or fewer.'),
    start_date: z.string().min(1, 'Choose a start date.'),
    end_date: z.string().min(1, 'Choose an end date.'),
    status: z.enum(YEAR_STATUSES),
    is_current: z.boolean(),
  })
  .refine(
    (values) =>
      !values.start_date || !values.end_date || values.end_date > values.start_date,
    { message: 'The end date must be after the start date.', path: ['end_date'] },
  )

type YearValues = z.infer<typeof yearSchema>

interface TermValues {
  term_number: string
  name: string
  start_date: string
  end_date: string
  status: YearStatus
}

function buildTermSchema(year: AcademicYear) {
  return z
    .object({
      term_number: z
        .string()
        .trim()
        .min(1, 'Enter a term number.')
        .refine(
          (value) => /^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= 10,
          'Use a whole number from 1 to 10.',
        ),
      name: z
        .string()
        .trim()
        .min(1, 'Enter a term name.')
        .max(50, 'Use 50 characters or fewer.'),
      start_date: z.string().min(1, 'Choose a start date.'),
      end_date: z.string().min(1, 'Choose an end date.'),
      status: z.enum(YEAR_STATUSES),
    })
    .refine(
      (values) =>
        !values.start_date || !values.end_date || values.end_date > values.start_date,
      { message: 'The end date must be after the start date.', path: ['end_date'] },
    )
    .refine(
      (values) =>
        !values.start_date ||
        !values.end_date ||
        (values.start_date >= year.start_date && values.end_date <= year.end_date),
      {
        message: `Dates must fall inside the academic year (${formatDate(year.start_date)} to ${formatDate(year.end_date)}).`,
        path: ['end_date'],
      },
    )
}

function AcademicYearDialog({
  year,
  open,
  onOpenChange,
}: {
  year?: AcademicYear
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<YearValues>({
    resolver: zodResolver(yearSchema),
    defaultValues: {
      name: year?.name ?? '',
      start_date: year?.start_date ?? '',
      end_date: year?.end_date ?? '',
      status: (year?.status as YearStatus | undefined) ?? 'PLANNED',
      is_current: year?.is_current ?? false,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: YearValues) => {
      if (year) {
        const { data } = await api.PATCH('/api/v1/academic-years/{year_id}', {
          params: { path: { year_id: year.id } },
          body: values,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/academic-years', { body: values })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'years'] })
      toast.success(year ? 'Academic year updated.' : 'Academic year created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{year ? 'Edit academic year' : 'New academic year'}</DialogTitle>
          <DialogDescription>
            {year
              ? 'Update the year dates or status. Mark the year as current to make it active.'
              : 'Add an academic year, then add its terms below.'}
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
            htmlFor="year-name"
            error={errors.name?.message}
            required
          >
            <Input id="year-name" autoFocus {...register('name')} />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Start date"
              htmlFor="year-start-date"
              error={errors.start_date?.message}
              required
            >
              <Input id="year-start-date" type="date" {...register('start_date')} />
            </FormField>
            <FormField
              label="End date"
              htmlFor="year-end-date"
              error={errors.end_date?.message}
              required
            >
              <Input id="year-end-date" type="date" {...register('end_date')} />
            </FormField>
          </div>

          <FormField
            label="Status"
            htmlFor="year-status"
            error={errors.status?.message}
          >
            <Select id="year-status" {...register('status')}>
              <option value="PLANNED">Planned</option>
              <option value="ACTIVE">Active</option>
              <option value="CLOSED">Closed</option>
            </Select>
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="year-is-current"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_current')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="year-is-current" className="cursor-pointer">
                Current academic year
              </Label>
              <p className="text-xs text-muted-foreground">
                Only one year can be current. This clears the current mark from any
                other year.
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
              {year ? 'Save changes' : 'Create year'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function AcademicTermDialog({
  year,
  term,
  defaultTermNumber,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  term?: AcademicTerm
  defaultTermNumber: number
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<TermValues>({
    resolver: zodResolver(buildTermSchema(year)),
    defaultValues: {
      term_number: String(term?.term_number ?? defaultTermNumber),
      name: term?.name ?? '',
      start_date: term?.start_date ?? '',
      end_date: term?.end_date ?? '',
      status: (term?.status as YearStatus | undefined) ?? 'PLANNED',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: TermValues) => {
      const body = {
        term_number: Number(values.term_number),
        name: values.name,
        start_date: values.start_date,
        end_date: values.end_date,
        status: values.status,
      }
      if (term) {
        const { data } = await api.PATCH(
          '/api/v1/academic-years/{year_id}/terms/{term_id}',
          {
            params: { path: { year_id: year.id, term_id: term.id } },
            body,
          },
        )
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/academic-years/{year_id}/terms', {
        params: { path: { year_id: year.id } },
        body,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['academics', 'terms', year.id],
      })
      toast.success(term ? 'Term updated.' : 'Term created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{term ? 'Edit term' : 'New term'}</DialogTitle>
          <DialogDescription>
            Term dates must fall inside {year.name} ({formatDate(year.start_date)} to{' '}
            {formatDate(year.end_date)}) and must not overlap another term.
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
              label="Term number"
              htmlFor="term-number"
              error={errors.term_number?.message}
              required
            >
              <Input
                id="term-number"
                type="number"
                min={1}
                max={10}
                inputMode="numeric"
                autoFocus
                {...register('term_number')}
              />
            </FormField>
            <FormField
              label="Name"
              htmlFor="term-name"
              error={errors.name?.message}
              required
              className="sm:col-span-2"
            >
              <Input id="term-name" placeholder="Term 1" {...register('name')} />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Start date"
              htmlFor="term-start-date"
              error={errors.start_date?.message}
              required
            >
              <Input id="term-start-date" type="date" {...register('start_date')} />
            </FormField>
            <FormField
              label="End date"
              htmlFor="term-end-date"
              error={errors.end_date?.message}
              required
            >
              <Input id="term-end-date" type="date" {...register('end_date')} />
            </FormField>
          </div>

          <FormField
            label="Status"
            htmlFor="term-status"
            error={errors.status?.message}
          >
            <Select id="term-status" {...register('status')}>
              <option value="PLANNED">Planned</option>
              <option value="ACTIVE">Active</option>
              <option value="CLOSED">Closed</option>
            </Select>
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
              {term ? 'Save changes' : 'Create term'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function TermsSection({ year, canManage }: { year: AcademicYear; canManage: boolean }) {
  const queryClient = useQueryClient()
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; term: AcademicTerm } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<AcademicTerm | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const termsQuery = useQuery({
    queryKey: ['academics', 'terms', year.id, { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET(
        '/api/v1/academic-years/{year_id}/terms',
        {
          params: {
            path: { year_id: year.id },
            query: {
              search: search || undefined,
              page,
              page_size: PAGE_SIZE,
            },
          },
        },
      )
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const terms = termsQuery.data?.items ?? []
  const pageCount = pageCountOf(termsQuery.data?.total ?? 0)

  const deleteMutation = useMutation({
    mutationFn: async (term: AcademicTerm) => {
      await api.DELETE('/api/v1/academic-years/{year_id}/terms/{term_id}', {
        params: { path: { year_id: year.id, term_id: term.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['academics', 'terms', year.id],
      })
      toast.success('Term deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const nextTermNumber = Math.min(
    10,
    terms.reduce((highest, term) => Math.max(highest, term.term_number), 0) + 1,
  )

  const columns: DataTableColumn<AcademicTerm>[] = [
    {
      key: 'term',
      header: 'Term',
      cell: (term) => (
        <span className="font-medium">
          Term {term.term_number} · {term.name}
        </span>
      ),
    },
    {
      key: 'start_date',
      header: 'Start date',
      cell: (term) => formatDate(term.start_date),
    },
    {
      key: 'end_date',
      header: 'End date',
      cell: (term) => formatDate(term.end_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (term) => <StatusBadge status={term.status} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (term) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit term ${term.term_number}`}
            onClick={() => setDialog({ mode: 'edit', term })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete term ${term.term_number}`}
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(term)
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
        <CardTitle>Terms · {year.name}</CardTitle>
        <CardDescription>
          Terms for {formatDate(year.start_date)} to {formatDate(year.end_date)}.
          {year.is_current ? ' This is the current academic year.' : ''}
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              Add term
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
          placeholder="Search term names"
          ariaLabel="Search terms"
        />
        <DataTable
          columns={columns}
          rows={terms}
          getRowId={(term) => term.id}
          isLoading={termsQuery.isLoading}
          error={termsQuery.error ? getErrorMessage(termsQuery.error) : null}
          emptyMessage="No terms in this academic year yet."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {dialog ? (
        <AcademicTermDialog
          key={dialog.mode === 'edit' ? dialog.term.id : 'new'}
          year={year}
          term={dialog.mode === 'edit' ? dialog.term : undefined}
          defaultTermNumber={nextTermNumber}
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
        title="Delete term"
        description={
          deleteTarget
            ? `Delete term ${deleteTarget.term_number} (${deleteTarget.name})? This cannot be undone.`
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

export function AcademicYearsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [selectedYearId, setSelectedYearId] = useState<string | null>(null)
  const [yearDialog, setYearDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; year: AcademicYear } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<AcademicYear | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const yearsQuery = useQuery({
    queryKey: ['academics', 'years', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/academic-years', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const years = yearsQuery.data?.items ?? []
  const pageCount = pageCountOf(yearsQuery.data?.total ?? 0)

  const selectedYear =
    years.find((year) => year.id === selectedYearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  const setCurrentMutation = useMutation({
    mutationFn: async (year: AcademicYear) => {
      const { data } = await api.PATCH('/api/v1/academic-years/{year_id}', {
        params: { path: { year_id: year.id } },
        body: { is_current: true },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'years'] })
      toast.success('Current academic year updated.')
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const deleteMutation = useMutation({
    mutationFn: async (year: AcademicYear) => {
      await api.DELETE('/api/v1/academic-years/{year_id}', {
        params: { path: { year_id: year.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'years'] })
      toast.success('Academic year deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<AcademicYear>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (year) => (
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{year.name}</span>
          {year.is_current ? (
            <Badge
              variant="outline"
              className="border-transparent bg-amber-100 text-amber-800"
            >
              Current
            </Badge>
          ) : null}
        </div>
      ),
    },
    {
      key: 'start_date',
      header: 'Start date',
      cell: (year) => formatDate(year.start_date),
    },
    {
      key: 'end_date',
      header: 'End date',
      cell: (year) => formatDate(year.end_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (year) => <StatusBadge status={year.status} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (year) => (
        <div className="flex flex-wrap justify-end gap-1">
          {canManage && !year.is_current ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setCurrentMutation.mutate(year)}
              disabled={setCurrentMutation.isPending}
            >
              Set current
            </Button>
          ) : null}
          <Button
            type="button"
            variant={selectedYear?.id === year.id ? 'secondary' : 'outline'}
            size="sm"
            aria-pressed={selectedYear?.id === year.id}
            onClick={() => setSelectedYearId(year.id)}
          >
            Terms
          </Button>
          {canManage ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Edit ${year.name}`}
              onClick={() => setYearDialog({ mode: 'edit', year })}
            >
              <Pencil aria-hidden="true" />
            </Button>
          ) : null}
          {canManage ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Delete ${year.name}`}
              onClick={() => {
                setDeleteError(null)
                setDeleteTarget(year)
              }}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Academic years</CardTitle>
          <CardDescription>
            Set up the school year and mark which year is current.
          </CardDescription>
          {canManage ? (
            <CardAction>
              <Button
                type="button"
                size="sm"
                onClick={() => setYearDialog({ mode: 'create' })}
              >
                <Plus aria-hidden="true" />
                New academic year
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
            placeholder="Search academic years"
            ariaLabel="Search academic years"
          />
          <DataTable
            columns={columns}
            rows={years}
            getRowId={(year) => year.id}
            isLoading={yearsQuery.isLoading}
            error={yearsQuery.error ? getErrorMessage(yearsQuery.error) : null}
            emptyMessage="No academic years yet."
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
      </Card>

      {selectedYear ? (
        <TermsSection key={selectedYear.id} year={selectedYear} canManage={canManage} />
      ) : !yearsQuery.isLoading && !yearsQuery.error ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Create an academic year to add its terms.
          </CardContent>
        </Card>
      ) : null}

      {yearDialog ? (
        <AcademicYearDialog
          key={yearDialog.mode === 'edit' ? yearDialog.year.id : 'new'}
          year={yearDialog.mode === 'edit' ? yearDialog.year : undefined}
          open
          onOpenChange={(open) => {
            if (!open) {
              setYearDialog(null)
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
        title="Delete academic year"
        description={
          deleteTarget
            ? `Delete "${deleteTarget.name}"? Years with terms cannot be deleted. This cannot be undone.`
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
    </div>
  )
}

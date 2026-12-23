import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'

import { GuardianFormDialog } from './guardian-form-dialog'

type Guardian = components['schemas']['GuardianResponse']

export function GuardiansPage() {
  const { user } = useAuth()
  const canCreate = user?.permissions.includes('students.create') ?? false
  const canUpdate = user?.permissions.includes('students.update') ?? false

  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; guardian: Guardian } | null
  >(null)

  const guardiansQuery = useQuery({
    queryKey: ['guardians', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/guardians', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const guardians = guardiansQuery.data?.items ?? []
  const pageCount = pageCountOf(guardiansQuery.data?.total ?? 0)

  const columns: DataTableColumn<Guardian>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (guardian) => (
        <Link
          to={`/app/guardians/${guardian.id}`}
          className="font-medium text-primary hover:underline"
        >
          {personName(guardian.person)}
        </Link>
      ),
    },
    {
      key: 'phone',
      header: 'Phone',
      cell: (guardian) => guardian.person.phone ?? '—',
    },
    {
      key: 'email',
      header: 'Email',
      cell: (guardian) => guardian.person.email ?? '—',
    },
    {
      key: 'occupation',
      header: 'Occupation',
      cell: (guardian) => guardian.occupation ?? '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (guardian) => (
        <div className="flex flex-wrap justify-end gap-1">
          <Button variant="outline" size="sm" asChild>
            <Link to={`/app/guardians/${guardian.id}`}>View</Link>
          </Button>
          {canUpdate ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Edit ${personName(guardian.person)}`}
              onClick={() => setDialog({ mode: 'edit', guardian })}
            >
              <Pencil aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Guardians"
        description="Guardian records and student relationships."
      />

      <Card>
        <CardHeader>
          <CardTitle>Guardian records</CardTitle>
          <CardDescription>
            Search by name or phone number. Link a guardian to a student from the
            student page.
          </CardDescription>
          {canCreate ? (
            <CardAction>
              <Button
                type="button"
                size="sm"
                onClick={() => setDialog({ mode: 'create' })}
              >
                <Plus aria-hidden="true" />
                New guardian
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            className="flex gap-2"
            onSubmit={(event) => {
              event.preventDefault()
              setSearch(searchInput.trim())
              setPage(1)
            }}
          >
            <Input
              aria-label="Search guardians"
              placeholder="Search by name or phone"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            <Button type="submit" variant="outline">
              Search
            </Button>
            {search ? (
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setSearchInput('')
                  setSearch('')
                  setPage(1)
                }}
              >
                Clear
              </Button>
            ) : null}
          </form>

          <DataTable
            columns={columns}
            rows={guardians}
            getRowId={(guardian) => guardian.id}
            isLoading={guardiansQuery.isLoading}
            error={guardiansQuery.error ? getErrorMessage(guardiansQuery.error) : null}
            emptyMessage={
              search ? 'No guardians match this search.' : 'No guardians yet.'
            }
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {dialog ? (
        <GuardianFormDialog
          key={dialog.mode === 'edit' ? dialog.guardian.id : 'new'}
          guardian={dialog.mode === 'edit' ? dialog.guardian : undefined}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}
    </div>
  )
}

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Pencil } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { DetailItem, DetailList } from '@/components/detail-list'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'
import { formatDate } from '@/lib/format'

import { GuardianFormDialog } from './guardian-form-dialog'

type GuardianLink = components['schemas']['StudentGuardianResponse']
type Student = components['schemas']['StudentResponse']

export function GuardianDetailPage() {
  const { guardianId } = useParams()
  const id = guardianId ?? ''
  const { user } = useAuth()
  const canUpdate = user?.permissions.includes('students.update') ?? false
  const [editOpen, setEditOpen] = useState(false)

  const guardianQuery = useQuery({
    queryKey: ['guardians', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/guardians/{guardian_id}', {
        params: { path: { guardian_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(id),
  })
  const guardian = guardianQuery.data

  const linksQuery = useQuery({
    queryKey: ['guardians', id, 'students'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/guardians/{guardian_id}/students', {
        params: { path: { guardian_id: id } },
      })
      return data ?? []
    },
    enabled: Boolean(id),
  })
  const links = linksQuery.data ?? []

  const studentsQuery = useQuery({
    queryKey: ['students', { status: '', search: '' }],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/students')
      return data ?? []
    },
  })
  const studentNames = new Map<string, Student>(
    (studentsQuery.data ?? []).map((student) => [student.id, student]),
  )

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/guardians">
        <ArrowLeft aria-hidden="true" />
        Back to guardians
      </Link>
    </Button>
  )

  if (guardianQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Guardian" description="Loading guardian record..." />
      </div>
    )
  }

  if (guardianQuery.error || !guardian) {
    return (
      <div className="space-y-6">
        <PageHeader title="Guardian" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the guardian</AlertTitle>
          <AlertDescription>
            {guardianQuery.error
              ? getErrorMessage(guardianQuery.error)
              : 'The guardian does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const person = guardian.person

  const columns: DataTableColumn<GuardianLink>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (link) => {
        const student = studentNames.get(link.student_id)
        return (
          <Link
            to={`/app/students/${link.student_id}`}
            className="font-medium text-primary hover:underline"
          >
            {student
              ? `${personName(student.person)} (${student.admission_number})`
              : 'Open student'}
          </Link>
        )
      },
    },
    {
      key: 'relationship',
      header: 'Relationship',
      cell: (link) => link.relationship,
    },
    {
      key: 'primary',
      header: 'Primary',
      cell: (link) =>
        link.is_primary ? (
          <Badge
            variant="outline"
            className="border-transparent bg-amber-100 text-amber-800"
          >
            Primary
          </Badge>
        ) : (
          '—'
        ),
    },
    {
      key: 'emergency',
      header: 'Emergency contact',
      cell: (link) => (link.is_emergency_contact ? 'Yes' : 'No'),
    },
    {
      key: 'notifications',
      header: 'Notifications',
      cell: (link) => (link.can_receive_notifications ? 'Yes' : 'No'),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title={personName(person)}
        description={guardian.occupation ?? 'Guardian'}
        actions={
          <>
            {backButton}
            {canUpdate ? (
              <Button size="sm" onClick={() => setEditOpen(true)}>
                <Pencil aria-hidden="true" />
                Edit
              </Button>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Guardian details</CardTitle>
          <CardDescription>Contact details for this guardian.</CardDescription>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Occupation">{guardian.occupation ?? '—'}</DetailItem>
            <DetailItem label="Phone">{person.phone ?? '—'}</DetailItem>
            <DetailItem label="Email">{person.email ?? '—'}</DetailItem>
            <DetailItem label="Date of birth">
              {person.date_of_birth ? formatDate(person.date_of_birth) : '—'}
            </DetailItem>
            <DetailItem label="Gender">{person.gender ?? '—'}</DetailItem>
            <DetailItem label="Address" className="sm:col-span-2 lg:col-span-3">
              {person.address ?? '—'}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Linked students</CardTitle>
          <CardDescription>
            Students this guardian is linked to. Manage links from each student page.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={columns}
            rows={links}
            getRowId={(link) => link.id}
            isLoading={linksQuery.isLoading}
            error={linksQuery.error ? getErrorMessage(linksQuery.error) : null}
            emptyMessage="This guardian is not linked to any student yet."
          />
        </CardContent>
      </Card>

      {editOpen ? (
        <GuardianFormDialog
          key={guardian.id}
          guardian={guardian}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditOpen(false)
            }
          }}
        />
      ) : null}
    </div>
  )
}

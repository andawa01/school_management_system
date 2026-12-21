import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Pencil } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import { DetailItem, DetailList } from '@/components/detail-list'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { DocumentsCard } from '@/features/documents/documents-card'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'
import { RecordStatusBadge } from '@/features/people/record-status-badge'
import { formatDate, formatEnumLabel } from '@/lib/format'

import { StaffFormDialog } from './staff-form-dialog'

export function StaffDetailPage() {
  const { staffId } = useParams()
  const id = staffId ?? ''
  const { user } = useAuth()
  const canManage = user?.permissions.includes('staff.manage') ?? false
  const [editOpen, setEditOpen] = useState(false)

  const staffQuery = useQuery({
    queryKey: ['staff', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/staff/{staff_id}', {
        params: { path: { staff_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(id),
  })
  const staff = staffQuery.data

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/staff">
        <ArrowLeft aria-hidden="true" />
        Back to staff
      </Link>
    </Button>
  )

  if (staffQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Staff member" description="Loading staff record..." />
      </div>
    )
  }

  if (staffQuery.error || !staff) {
    return (
      <div className="space-y-6">
        <PageHeader title="Staff member" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the staff member</AlertTitle>
          <AlertDescription>
            {staffQuery.error
              ? getErrorMessage(staffQuery.error)
              : 'The staff record does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const person = staff.person

  return (
    <div className="space-y-6">
      <PageHeader
        title={personName(person)}
        description={`Employee number ${staff.employee_number}`}
        actions={
          <>
            {backButton}
            {canManage ? (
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
          <CardTitle>Staff details</CardTitle>
          <CardDescription>
            Personal and employment details for this staff member.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Employee number">{staff.employee_number}</DetailItem>
            <DetailItem label="Department">{staff.department?.name ?? '—'}</DetailItem>
            <DetailItem label="Job title">{staff.job_title}</DetailItem>
            <DetailItem label="Employment type">
              {formatEnumLabel(staff.employment_type)}
            </DetailItem>
            <DetailItem label="Employment status">
              <RecordStatusBadge status={staff.employment_status} />
            </DetailItem>
            <DetailItem label="Hire date">{formatDate(staff.hire_date)}</DetailItem>
            <DetailItem label="Date of birth">
              {person.date_of_birth ? formatDate(person.date_of_birth) : '—'}
            </DetailItem>
            <DetailItem label="Gender">{person.gender ?? '—'}</DetailItem>
            <DetailItem label="Phone">{person.phone ?? '—'}</DetailItem>
            <DetailItem label="Email">{person.email ?? '—'}</DetailItem>
            <DetailItem label="Address" className="sm:col-span-2 lg:col-span-3">
              {person.address ?? '—'}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <DocumentsCard ownerType="staff" ownerId={staff.id} canManage={canManage} />

      {editOpen ? (
        <StaffFormDialog
          key={staff.id}
          staff={staff}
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

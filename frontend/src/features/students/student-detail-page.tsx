import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Pencil } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { ConfirmDialog } from '@/components/confirm-dialog'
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
import { formatDate } from '@/lib/format'

import { StudentFormDialog } from './student-form-dialog'
import { StudentGuardiansCard } from './student-guardians-card'

export function StudentDetailPage() {
  const { studentId } = useParams()
  const id = studentId ?? ''
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canUpdate = user?.permissions.includes('students.update') ?? false
  const canArchive = user?.permissions.includes('students.archive') ?? false

  const [editOpen, setEditOpen] = useState(false)
  const [archiveOpen, setArchiveOpen] = useState(false)
  const [archiveError, setArchiveError] = useState<string | null>(null)

  const studentQuery = useQuery({
    queryKey: ['students', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/students/{student_id}', {
        params: { path: { student_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(id),
  })
  const student = studentQuery.data

  const archiveMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/students/{student_id}/archive', {
        params: { path: { student_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      toast.success('Student archived.')
      setArchiveOpen(false)
      setArchiveError(null)
    },
    onError: (error) => {
      setArchiveError(getErrorMessage(error))
    },
  })

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/students">
        <ArrowLeft aria-hidden="true" />
        Back to students
      </Link>
    </Button>
  )

  if (studentQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Student" description="Loading student record..." />
      </div>
    )
  }

  if (studentQuery.error || !student) {
    return (
      <div className="space-y-6">
        <PageHeader title="Student" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the student</AlertTitle>
          <AlertDescription>
            {studentQuery.error
              ? getErrorMessage(studentQuery.error)
              : 'The student does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const person = student.person

  return (
    <div className="space-y-6">
      <PageHeader
        title={personName(person)}
        description={`Admission number ${student.admission_number}`}
        actions={
          <>
            {backButton}
            {canUpdate ? (
              <Button size="sm" onClick={() => setEditOpen(true)}>
                <Pencil aria-hidden="true" />
                Edit
              </Button>
            ) : null}
            {canArchive && student.status !== 'ARCHIVED' ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setArchiveError(null)
                  setArchiveOpen(true)
                }}
              >
                Archive
              </Button>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Student details</CardTitle>
          <CardDescription>
            Personal details and admission record for this student.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Admission number">{student.admission_number}</DetailItem>
            <DetailItem label="Admission date">
              {formatDate(student.admission_date)}
            </DetailItem>
            <DetailItem label="Status">
              <RecordStatusBadge status={student.status} />
            </DetailItem>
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

      <StudentGuardiansCard studentId={student.id} canUpdate={canUpdate} />

      <DocumentsCard ownerType="student" ownerId={student.id} canManage={canUpdate} />

      {editOpen ? (
        <StudentFormDialog
          key={student.id}
          student={student}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditOpen(false)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={archiveOpen}
        onOpenChange={(open) => {
          setArchiveOpen(open)
          if (!open) {
            setArchiveError(null)
          }
        }}
        title="Archive student"
        description={`Archive ${personName(person)} (${student.admission_number})? The record and its number are kept.`}
        confirmLabel="Archive"
        onConfirm={() => archiveMutation.mutate()}
        isPending={archiveMutation.isPending}
        error={archiveError}
      />
    </div>
  )
}

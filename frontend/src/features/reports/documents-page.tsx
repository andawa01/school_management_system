import { useState } from 'react'

import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { DocumentsCard } from '@/features/documents/documents-card'
import {
  staffName,
  studentLabel,
  useStaffList,
  useStudentsList,
} from '@/features/enrollment/lookups'

function StudentDocumentsTab() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('students.update') ?? false
  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []
  const [studentId, setStudentId] = useState('')

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Choose a student</CardTitle>
        </CardHeader>
        <CardContent>
          <label htmlFor="document-student" className="sr-only">
            Student
          </label>
          <Select
            id="document-student"
            className="sm:max-w-md"
            value={studentId}
            onChange={(event) => setStudentId(event.target.value)}
          >
            <option value="">Select a student</option>
            {students.map((student) => (
              <option key={student.id} value={student.id}>
                {studentLabel(students, student.id)}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {studentId ? (
        <DocumentsCard ownerType="student" ownerId={studentId} canManage={canManage} />
      ) : (
        <Alert>
          <AlertDescription>
            Choose a student to see or upload their documents.
          </AlertDescription>
        </Alert>
      )}
    </div>
  )
}

function StaffDocumentsTab() {
  const staffQuery = useStaffList()
  const staff = staffQuery.data ?? []
  const [staffId, setStaffId] = useState('')

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Choose a staff member</CardTitle>
        </CardHeader>
        <CardContent>
          <label htmlFor="document-staff" className="sr-only">
            Staff member
          </label>
          <Select
            id="document-staff"
            className="sm:max-w-md"
            value={staffId}
            onChange={(event) => setStaffId(event.target.value)}
          >
            <option value="">Select a staff member</option>
            {staff.map((member) => (
              <option key={member.id} value={member.id}>
                {staffName(staff, member.id)} ({member.employee_number})
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {staffId ? (
        <DocumentsCard ownerType="staff" ownerId={staffId} canManage />
      ) : (
        <Alert>
          <AlertDescription>
            Choose a staff member to see or upload their documents.
          </AlertDescription>
        </Alert>
      )}
    </div>
  )
}

export function DocumentsPage() {
  const { user } = useAuth()
  const permissions = user?.permissions ?? []
  const canViewStudents = permissions.includes('students.read')
  const canManageStaff = permissions.includes('staff.manage')

  const tabs: { value: string; label: string }[] = []
  if (canViewStudents) {
    tabs.push({ value: 'students', label: 'Student documents' })
  }
  if (canManageStaff) {
    tabs.push({ value: 'staff', label: 'Staff documents' })
  }

  const [tab, setTab] = useState('')
  const activeTab = tabs.some((item) => item.value === tab)
    ? tab
    : (tabs[0]?.value ?? '')

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="Private student and staff documents."
      />

      {tabs.length === 0 ? (
        <Alert>
          <AlertDescription>Your account has no document permissions.</AlertDescription>
        </Alert>
      ) : (
        <Tabs value={activeTab} onValueChange={setTab}>
          <TabsList>
            {tabs.map((item) => (
              <TabsTrigger key={item.value} value={item.value}>
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>

          {canViewStudents ? (
            <TabsContent value="students">
              <StudentDocumentsTab />
            </TabsContent>
          ) : null}

          {canManageStaff ? (
            <TabsContent value="staff">
              <StaffDocumentsTab />
            </TabsContent>
          ) : null}
        </Tabs>
      )}
    </div>
  )
}

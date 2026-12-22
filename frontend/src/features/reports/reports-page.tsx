import { useState } from 'react'

import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'

import { AcademicReportsTab } from './academic-reports-tab'
import { AttendanceReportsTab } from './attendance-reports-tab'
import { ExportRequestsTab } from './export-requests-tab'
import { FinancialReportsTab } from './financial-reports-tab'
import { StaffReportsTab } from './staff-reports-tab'
import { StudentReportsTab } from './student-reports-tab'

export function ReportsPage() {
  const { user } = useAuth()
  const permissions = user?.permissions ?? []
  const canReadStudents = permissions.includes('students.read')
  const canReadAttendance = permissions.includes('attendance.read')
  const canReadAcademic = permissions.includes('reports.academic.read')
  const canReadFinancial = permissions.includes('reports.financial.read')
  const canReadStaff = permissions.includes('staff.manage')
  const canExport = permissions.includes('reports.export')

  const tabs: { value: string; label: string }[] = []
  if (canReadStudents) {
    tabs.push({ value: 'students', label: 'Students' })
  }
  if (canReadAttendance) {
    tabs.push({ value: 'attendance', label: 'Attendance' })
  }
  if (canReadAcademic) {
    tabs.push({ value: 'academic', label: 'Academics' })
  }
  if (canReadFinancial) {
    tabs.push({ value: 'financial', label: 'Financial' })
  }
  if (canReadStaff) {
    tabs.push({ value: 'staff', label: 'Staff' })
  }
  if (canExport) {
    tabs.push({ value: 'exports', label: 'Exports' })
  }

  const [tab, setTab] = useState('')
  const activeTab = tabs.some((item) => item.value === tab)
    ? tab
    : (tabs[0]?.value ?? '')

  return (
    <div className="space-y-6">
      <PageHeader title="Reports" description="Reports and exports for each module." />

      {tabs.length === 0 ? (
        <Alert>
          <AlertDescription>Your account has no report permissions.</AlertDescription>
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

          {canReadStudents ? (
            <TabsContent value="students">
              <StudentReportsTab />
            </TabsContent>
          ) : null}

          {canReadAttendance ? (
            <TabsContent value="attendance">
              <AttendanceReportsTab />
            </TabsContent>
          ) : null}

          {canReadAcademic ? (
            <TabsContent value="academic">
              <AcademicReportsTab />
            </TabsContent>
          ) : null}

          {canReadFinancial ? (
            <TabsContent value="financial">
              <FinancialReportsTab />
            </TabsContent>
          ) : null}

          {canReadStaff ? (
            <TabsContent value="staff">
              <StaffReportsTab />
            </TabsContent>
          ) : null}

          {canExport ? (
            <TabsContent value="exports">
              <ExportRequestsTab />
            </TabsContent>
          ) : null}
        </Tabs>
      )}
    </div>
  )
}

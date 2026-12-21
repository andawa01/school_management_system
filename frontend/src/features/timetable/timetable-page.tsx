import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { useAcademicYears } from '@/features/enrollment/lookups'

import { AssignmentsTab } from './assignments-tab'
import { ClassTimetableTab } from './class-timetable-tab'
import { TeacherTimetableTab } from './teacher-timetable-tab'

export function TimetablePage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('timetable.manage') ?? false

  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  return (
    <div className="space-y-6">
      <PageHeader
        title="Timetable"
        description="Class and teacher schedules, subject assignments and conflict-safe lesson editing."
      />

      {yearsQuery.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading academic years...
          </CardContent>
        </Card>
      ) : yearsQuery.error ? (
        <Alert variant="destructive">
          <AlertDescription>{getErrorMessage(yearsQuery.error)}</AlertDescription>
        </Alert>
      ) : !selectedYear ? (
        <Alert>
          <AlertDescription>
            Add an academic year in Academics before you use the timetable.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label
              htmlFor="timetable-year"
              className="text-sm font-medium text-muted-foreground"
            >
              Academic year
            </label>
            <Select
              id="timetable-year"
              className="sm:w-64"
              value={selectedYear.id}
              onChange={(event) => setYearId(event.target.value)}
            >
              {years.map((year) => (
                <option key={year.id} value={year.id}>
                  {year.name}
                  {year.is_current ? ' (current)' : ''}
                </option>
              ))}
            </Select>
          </div>

          <Tabs defaultValue="class">
            <div className="overflow-x-auto">
              <TabsList>
                <TabsTrigger value="class">Class timetable</TabsTrigger>
                <TabsTrigger value="teacher">Teacher timetable</TabsTrigger>
                <TabsTrigger value="assignments">Subject assignments</TabsTrigger>
              </TabsList>
            </div>
            <TabsContent value="class">
              <ClassTimetableTab year={selectedYear} canManage={canManage} />
            </TabsContent>
            <TabsContent value="teacher">
              <TeacherTimetableTab year={selectedYear} canManage={canManage} />
            </TabsContent>
            <TabsContent value="assignments">
              <AssignmentsTab year={selectedYear} canManage={canManage} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}

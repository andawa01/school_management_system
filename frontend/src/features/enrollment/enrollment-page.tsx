import { useState } from 'react'

import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { getErrorMessage } from '@/api/client'

import { ClassTeachersTab } from './class-teachers-tab'
import { EnrollmentsTab, RosterTab, UnassignedTab } from './enrollment-tabs'
import { useAcademicYears } from './lookups'
import { PromotionsTab } from './promotions-tab'

export function EnrollmentPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('enrollments.manage') ?? false
  const canPromote = user?.permissions.includes('enrollments.promote') ?? false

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
        title="Enrollment"
        description="Enroll students, place them in classes, transfer classes and review annual promotion."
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
            Add an academic year in Academics before you manage enrollment.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label
              htmlFor="enrollment-year"
              className="text-sm font-medium text-muted-foreground"
            >
              Academic year
            </label>
            <Select
              id="enrollment-year"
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

          <Tabs defaultValue="enrollments">
            <div className="overflow-x-auto">
              <TabsList>
                <TabsTrigger value="enrollments">Enrollments</TabsTrigger>
                <TabsTrigger value="unassigned">Unassigned</TabsTrigger>
                <TabsTrigger value="roster">Class roster</TabsTrigger>
                <TabsTrigger value="teachers">Class teachers</TabsTrigger>
                <TabsTrigger value="promotions">Promotions</TabsTrigger>
              </TabsList>
            </div>
            <TabsContent value="enrollments">
              <EnrollmentsTab year={selectedYear} canManage={canManage} />
            </TabsContent>
            <TabsContent value="unassigned">
              <UnassignedTab year={selectedYear} canManage={canManage} />
            </TabsContent>
            <TabsContent value="roster">
              <RosterTab year={selectedYear} />
            </TabsContent>
            <TabsContent value="teachers">
              <ClassTeachersTab year={selectedYear} canManage={canManage} />
            </TabsContent>
            <TabsContent value="promotions">
              <PromotionsTab year={selectedYear} canPromote={canPromote} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}

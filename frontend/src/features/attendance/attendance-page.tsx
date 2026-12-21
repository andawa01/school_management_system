import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAcademicYears } from '@/features/enrollment/lookups'

import { CorrectionsTab } from './corrections-tab'
import { SessionsTab } from './sessions-tab'
import { SummaryTab } from './summary-tab'

export function AttendancePage() {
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
        title="Attendance"
        description="Full-day attendance sessions, correction requests and attendance summaries."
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
            Add an academic year in Academics before you use attendance.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label
              htmlFor="attendance-year"
              className="text-sm font-medium text-muted-foreground"
            >
              Academic year
            </label>
            <Select
              id="attendance-year"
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

          <Tabs defaultValue="sessions">
            <div className="overflow-x-auto">
              <TabsList>
                <TabsTrigger value="sessions">Sessions</TabsTrigger>
                <TabsTrigger value="corrections">Corrections</TabsTrigger>
                <TabsTrigger value="summary">Summary</TabsTrigger>
              </TabsList>
            </div>
            <TabsContent value="sessions">
              <SessionsTab year={selectedYear} />
            </TabsContent>
            <TabsContent value="corrections">
              <CorrectionsTab />
            </TabsContent>
            <TabsContent value="summary">
              <SummaryTab year={selectedYear} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}

import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { useAcademicYears } from '@/features/enrollment/lookups'

import { AssessmentsTab } from './assessments-tab'
import { GradingScalesTab } from './grading-scales-tab'

export function AssessmentsPage() {
  const { user } = useAuth()
  const canView = user?.permissions.includes('assessments.create') ?? false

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
        title="Assessments"
        description="Grading scales, assessment setup, marks entry, submission and review."
      />

      {!canView ? (
        <Alert>
          <AlertDescription>
            You need the assessments.create permission to view assessments.
          </AlertDescription>
        </Alert>
      ) : yearsQuery.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading academic years...
          </CardContent>
        </Card>
      ) : yearsQuery.error ? (
        <Alert variant="destructive">
          <AlertDescription>{getErrorMessage(yearsQuery.error)}</AlertDescription>
        </Alert>
      ) : (
        <>
          {selectedYear ? (
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
              <label
                htmlFor="assessments-year"
                className="text-sm font-medium text-muted-foreground"
              >
                Academic year
              </label>
              <Select
                id="assessments-year"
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
          ) : (
            <Alert>
              <AlertDescription>
                Add an academic year in Academics before you use assessments.
              </AlertDescription>
            </Alert>
          )}

          <Tabs defaultValue="assessments">
            <div className="overflow-x-auto">
              <TabsList>
                <TabsTrigger value="assessments">Assessments</TabsTrigger>
                <TabsTrigger value="grading-scales">Grading scales</TabsTrigger>
              </TabsList>
            </div>
            <TabsContent value="assessments">
              {selectedYear ? (
                <AssessmentsTab year={selectedYear} />
              ) : (
                <Alert>
                  <AlertDescription>
                    Add an academic year in Academics before you create assessments.
                  </AlertDescription>
                </Alert>
              )}
            </TabsContent>
            <TabsContent value="grading-scales">
              <GradingScalesTab />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  )
}

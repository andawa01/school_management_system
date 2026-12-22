import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { useAcademicYears } from '@/features/enrollment/lookups'

import { PublishedResultsTab } from './published-results-tab'
import { ReportCardTab } from './report-card-tab'
import { ResultCorrectionsTab } from './result-corrections-tab'

const RESULTS_PERMISSIONS = [
  'results.enter',
  'results.review',
  'results.correct.request',
  'results.correct.approve',
]

export function ResultsPage() {
  const { user } = useAuth()
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  const canReadPublished = user?.permissions.includes('reports.academic.read') ?? false
  const canViewCorrections = user
    ? RESULTS_PERMISSIONS.some((permission) => user.permissions.includes(permission))
    : false

  const tabs = [
    ...(canReadPublished ? [{ value: 'published', label: 'Published results' }] : []),
    ...(canViewCorrections ? [{ value: 'corrections', label: 'Corrections' }] : []),
    ...(canReadPublished ? [{ value: 'report-card', label: 'Report card' }] : []),
  ]
  const [tab, setTab] = useState('')
  const activeTab = tabs.some((item) => item.value === tab)
    ? tab
    : (tabs[0]?.value ?? '')

  return (
    <div className="space-y-6">
      <PageHeader
        title="Results"
        description="Published results, result correction requests and report card previews."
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
      ) : tabs.length === 0 ? (
        <Alert>
          <AlertDescription>
            Your account has no permission to view results.
          </AlertDescription>
        </Alert>
      ) : !selectedYear ? (
        <Alert>
          <AlertDescription>
            Add an academic year in Academics before you use results.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label
              htmlFor="results-year"
              className="text-sm font-medium text-muted-foreground"
            >
              Academic year
            </label>
            <Select
              id="results-year"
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

          <Tabs value={activeTab} onValueChange={setTab}>
            <div className="overflow-x-auto">
              <TabsList>
                {tabs.map((item) => (
                  <TabsTrigger key={item.value} value={item.value}>
                    {item.label}
                  </TabsTrigger>
                ))}
              </TabsList>
            </div>
            {canReadPublished ? (
              <TabsContent value="published">
                <PublishedResultsTab year={selectedYear} />
              </TabsContent>
            ) : null}
            {canViewCorrections ? (
              <TabsContent value="corrections">
                <ResultCorrectionsTab />
              </TabsContent>
            ) : null}
            {canReadPublished ? (
              <TabsContent value="report-card">
                <ReportCardTab year={selectedYear} />
              </TabsContent>
            ) : null}
          </Tabs>
        </>
      )}
    </div>
  )
}

import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { useAcademicYears } from '@/features/enrollment/lookups'
import { FinanceReportsTab } from '@/features/finance/finance-reports-tab'

export function FinancialReportsTab() {
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  if (yearsQuery.isLoading) {
    return (
      <Card>
        <CardContent className="text-sm text-muted-foreground">
          Loading academic years...
        </CardContent>
      </Card>
    )
  }

  if (yearsQuery.error) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{getErrorMessage(yearsQuery.error)}</AlertDescription>
      </Alert>
    )
  }

  if (!selectedYear) {
    return (
      <Alert>
        <AlertDescription>
          Add an academic year in Academics before you view financial reports.
        </AlertDescription>
      </Alert>
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label htmlFor="financial-reports-year" className="text-sm font-medium">
            Academic year
          </label>
          <Select
            id="financial-reports-year"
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
        </CardContent>
      </Card>

      <FinanceReportsTab year={selectedYear} />
    </div>
  )
}

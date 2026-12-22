import { useState } from 'react'
import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/use-auth'
import { useAcademicYears } from '@/features/enrollment/lookups'

import { FeesTab } from './fees-tab'
import { InvoicesTab } from './invoices-tab'
import { PaymentMethodsTab } from './payment-methods-tab'
import { PaymentsTab } from './payments-tab'
import { RefundsTab } from './refunds-tab'
import { ReversalsTab } from './reversals-tab'
import { FinanceReportsTab } from './finance-reports-tab'

export function FinancePage() {
  const { user } = useAuth()
  const canViewFinance = user?.permissions.includes('finance.read') ?? false
  const canManageFees = user?.permissions.includes('finance.fees.manage') ?? false
  const canManagePaymentMethods =
    user?.permissions.includes('finance.payment_method.manage') ?? false

  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const [yearId, setYearId] = useState('')
  const selectedYear =
    years.find((year) => year.id === yearId) ??
    years.find((year) => year.is_current) ??
    years[0] ??
    null

  const tabs = []
  if (canManageFees) tabs.push({ value: 'fees', label: 'Fees' })
  if (canViewFinance) {
    tabs.push({ value: 'invoices', label: 'Invoices' })
    tabs.push({ value: 'payments', label: 'Payments' })
    tabs.push({ value: 'refunds', label: 'Refunds' })
    tabs.push({ value: 'reversals', label: 'Adjustments' })
    tabs.push({ value: 'reports', label: 'Reports' })
  }
  if (canManagePaymentMethods) {
    tabs.push({ value: 'methods', label: 'Payment methods' })
  }

  const [tab, setTab] = useState('')
  const activeTab = tabs.some((item) => item.value === tab)
    ? tab
    : (tabs[0]?.value ?? '')

  if (yearsQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Finance"
          description="Manage fees, invoices, payments, refunds and reconciliation."
        />
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading academic years...
          </CardContent>
        </Card>
      </div>
    )
  }

  if (yearsQuery.error) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Finance"
          description="Manage fees, invoices, payments, refunds and reconciliation."
        />
        <Alert variant="destructive">
          <AlertDescription>{getErrorMessage(yearsQuery.error)}</AlertDescription>
        </Alert>
      </div>
    )
  }

  if (!selectedYear) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Finance"
          description="Manage fees, invoices, payments, refunds and reconciliation."
        />
        <Alert>
          <AlertDescription>
            Add an academic year in Academics before you use finance.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  if (tabs.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Finance"
          description="Manage fees, invoices, payments, refunds and reconciliation."
        />
        <Alert>
          <AlertDescription>Your account has no finance permissions.</AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Finance"
        description="Manage fees, invoices, payments, refunds and reconciliation."
      />

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <label
          htmlFor="finance-year"
          className="text-sm font-medium text-muted-foreground"
        >
          Academic year
        </label>
        <Select
          id="finance-year"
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
        <TabsList>
          {tabs.map((item) => (
            <TabsTrigger key={item.value} value={item.value}>
              {item.label}
            </TabsTrigger>
          ))}
        </TabsList>

        {canManageFees ? (
          <TabsContent value="fees">
            <FeesTab year={selectedYear} />
          </TabsContent>
        ) : null}

        {canViewFinance ? (
          <TabsContent value="invoices">
            <InvoicesTab year={selectedYear} />
          </TabsContent>
        ) : null}

        {canViewFinance ? (
          <TabsContent value="payments">
            <PaymentsTab />
          </TabsContent>
        ) : null}

        {canViewFinance ? (
          <TabsContent value="refunds">
            <RefundsTab />
          </TabsContent>
        ) : null}

        {canViewFinance ? (
          <TabsContent value="reversals">
            <ReversalsTab />
          </TabsContent>
        ) : null}

        {canViewFinance ? (
          <TabsContent value="reports">
            <FinanceReportsTab year={selectedYear} />
          </TabsContent>
        ) : null}

        {canManagePaymentMethods ? (
          <TabsContent value="methods">
            <PaymentMethodsTab />
          </TabsContent>
        ) : null}
      </Tabs>
    </div>
  )
}

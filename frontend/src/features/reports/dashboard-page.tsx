import type { ReactNode } from 'react'
import { getErrorMessage } from '@/api/client'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { formatMoney } from '@/features/finance/finance-rules'
import { useCurrency } from '@/features/finance/finance-lookups'
import { formatDateTime } from '@/lib/format'

import { useDashboard } from './report-lookups'

function StatCard({ label, value }: { label: string; value: ReactNode }) {
  return (
    <Card>
      <CardContent className="space-y-1">
        <p className="text-sm text-muted-foreground">{label}</p>
        <p className="text-2xl font-semibold tracking-tight">{value}</p>
      </CardContent>
    </Card>
  )
}

function StatGrid({ children }: { children: ReactNode }) {
  return <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
}

function DashboardSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  )
}

export function DashboardPage() {
  const currency = useCurrency()
  const dashboardQuery = useDashboard()
  const data = dashboardQuery.data

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Role-specific overview of the school."
      />

      {dashboardQuery.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }, (_, index) => (
            <Card key={index}>
              <CardContent className="space-y-2">
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-8 w-20" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : dashboardQuery.error ? (
        <Alert variant="destructive">
          <AlertDescription>{getErrorMessage(dashboardQuery.error)}</AlertDescription>
        </Alert>
      ) : !data || data.views.length === 0 ? (
        <Alert>
          <AlertDescription>
            Your account has no dashboard role. Contact an administrator.
          </AlertDescription>
        </Alert>
      ) : (
        <>
          <p className="text-xs text-muted-foreground">
            Updated {formatDateTime(data.generated_at)}
          </p>

          {data.admin ? (
            <DashboardSection title="Admin overview">
              <StatGrid>
                <StatCard label="Active students" value={data.admin.active_students} />
                <StatCard label="Active staff" value={data.admin.active_staff} />
                <StatCard label="Active classes" value={data.admin.active_classes} />
                <StatCard label="Total guardians" value={data.admin.total_guardians} />
                <StatCard
                  label="Collections this month"
                  value={formatMoney(data.admin.collections_this_month, currency)}
                />
                <StatCard
                  label="Outstanding total"
                  value={formatMoney(data.admin.outstanding_total, currency)}
                />
              </StatGrid>
            </DashboardSection>
          ) : null}

          {data.head_teacher ? (
            <DashboardSection title="Head teacher overview">
              <StatGrid>
                <StatCard
                  label="Active students"
                  value={data.head_teacher.active_students}
                />
                <StatCard label="Active staff" value={data.head_teacher.active_staff} />
                <StatCard
                  label="Active classes"
                  value={data.head_teacher.active_classes}
                />
                <StatCard
                  label="Published assessments"
                  value={data.head_teacher.published_assessments}
                />
                <StatCard
                  label="Attendance rate"
                  value={`${data.head_teacher.attendance_rate}%`}
                />
              </StatGrid>
            </DashboardSection>
          ) : null}

          {data.teacher ? (
            <DashboardSection title="Teacher overview">
              <StatGrid>
                <StatCard
                  label="Assigned classes"
                  value={data.teacher.assigned_classes}
                />
                <StatCard
                  label="Assigned students"
                  value={data.teacher.assigned_students}
                />
                <StatCard
                  label="Today's sessions"
                  value={data.teacher.today_sessions}
                />
              </StatGrid>
            </DashboardSection>
          ) : null}

          {data.accountant ? (
            <DashboardSection title="Accountant overview">
              <StatGrid>
                <StatCard
                  label="Collections this month"
                  value={formatMoney(data.accountant.collections_this_month, currency)}
                />
                <StatCard
                  label="Outstanding total"
                  value={formatMoney(data.accountant.outstanding_total, currency)}
                />
                <StatCard
                  label="Overdue invoices"
                  value={data.accountant.overdue_invoice_count}
                />
                <StatCard label="Invoices" value={data.accountant.invoice_count} />
                <StatCard
                  label="Payments this month"
                  value={data.accountant.payments_this_month}
                />
              </StatGrid>
            </DashboardSection>
          ) : null}

          {data.receptionist ? (
            <DashboardSection title="Receptionist overview">
              <StatGrid>
                <StatCard
                  label="Active students"
                  value={data.receptionist.active_students}
                />
                <StatCard
                  label="Students admitted this month"
                  value={data.receptionist.students_admitted_this_month}
                />
                <StatCard
                  label="Total guardians"
                  value={data.receptionist.total_guardians}
                />
                <StatCard
                  label="Enrollments this year"
                  value={data.receptionist.enrollments_current_year}
                />
              </StatGrid>
            </DashboardSection>
          ) : null}
        </>
      )}
    </div>
  )
}

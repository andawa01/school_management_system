import { Badge } from '@/components/ui/badge'
import { formatEnumLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const INVOICE_STYLES: Record<string, string> = {
  DRAFT: 'border-transparent bg-slate-100 text-slate-700',
  ISSUED: 'border-transparent bg-sky-100 text-sky-800',
  PARTIALLY_PAID: 'border-transparent bg-amber-100 text-amber-800',
  PAID: 'border-transparent bg-emerald-100 text-emerald-700',
  OVERDUE: 'border-transparent bg-red-100 text-red-800',
  VOID: 'border-transparent bg-slate-200 text-slate-600',
}

export function InvoiceStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(INVOICE_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const PAYMENT_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  COMPLETED: 'border-transparent bg-emerald-100 text-emerald-700',
  PARTIALLY_REVERSED: 'border-transparent bg-amber-100 text-amber-800',
  REVERSED: 'border-transparent bg-red-100 text-red-800',
  FAILED: 'border-transparent bg-red-100 text-red-800',
}

export function PaymentStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(PAYMENT_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const REFUND_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-sky-100 text-sky-800',
  COMPLETED: 'border-transparent bg-emerald-100 text-emerald-700',
  FAILED: 'border-transparent bg-red-100 text-red-800',
  REJECTED: 'border-transparent bg-red-100 text-red-800',
}

export function RefundStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(REFUND_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const ADJUSTMENT_REQUEST_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-emerald-100 text-emerald-700',
  REJECTED: 'border-transparent bg-red-100 text-red-800',
}

export function AdjustmentRequestStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        ADJUSTMENT_REQUEST_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

export function ActiveStatusBadge({ active }: { active: boolean }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        active
          ? 'border-transparent bg-emerald-100 text-emerald-700'
          : 'border-transparent bg-slate-200 text-slate-600',
      )}
    >
      {active ? 'Active' : 'Inactive'}
    </Badge>
  )
}

export function BalancedBadge({ balanced }: { balanced: boolean }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        balanced
          ? 'border-transparent bg-emerald-100 text-emerald-700'
          : 'border-transparent bg-red-100 text-red-800',
      )}
    >
      {balanced ? 'Balanced' : 'Unbalanced'}
    </Badge>
  )
}

import { Badge } from '@/components/ui/badge'
import { formatEnumLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const WORKFLOW_STYLES: Record<string, string> = {
  NOT_SUBMITTED: 'border-transparent bg-slate-100 text-slate-700',
  SUBMITTED: 'border-transparent bg-sky-100 text-sky-800',
  RETURNED: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-emerald-100 text-emerald-700',
  PUBLISHED: 'border-transparent bg-violet-100 text-violet-800',
}

export function WorkflowStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(WORKFLOW_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const OPERATIONAL_STYLES: Record<string, string> = {
  OPEN: 'border-transparent bg-emerald-100 text-emerald-700',
  CLOSED: 'border-transparent bg-slate-200 text-slate-700',
  CANCELLED: 'border-transparent bg-red-100 text-red-800',
}

export function OperationalStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(OPERATIONAL_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const SCALE_STYLES: Record<string, string> = {
  DRAFT: 'border-transparent bg-amber-100 text-amber-800',
  ACTIVE: 'border-transparent bg-emerald-100 text-emerald-700',
  ARCHIVED: 'border-transparent bg-slate-200 text-slate-700',
}

export function GradingScaleStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(SCALE_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const CORRECTION_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-emerald-100 text-emerald-700',
  REJECTED: 'border-transparent bg-red-100 text-red-800',
}

export function ResultCorrectionStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(CORRECTION_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

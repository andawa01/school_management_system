import { Badge } from '@/components/ui/badge'
import { formatEnumLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const ANNOUNCEMENT_STATUS_STYLES: Record<string, string> = {
  DRAFT: 'border-transparent bg-slate-100 text-slate-700',
  PUBLISHED: 'border-transparent bg-emerald-100 text-emerald-700',
  ARCHIVED: 'border-transparent bg-slate-200 text-slate-600',
}

export function AnnouncementStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        ANNOUNCEMENT_STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const ACADEMIC_EVENT_STATUS_STYLES: Record<string, string> = {
  DRAFT: 'border-transparent bg-slate-100 text-slate-700',
  PUBLISHED: 'border-transparent bg-emerald-100 text-emerald-700',
  CANCELLED: 'border-transparent bg-red-100 text-red-800',
}

export function AcademicEventStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        ACADEMIC_EVENT_STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const OUTBOX_STATUS_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  PROCESSING: 'border-transparent bg-sky-100 text-sky-800',
  COMPLETED: 'border-transparent bg-emerald-100 text-emerald-700',
  FAILED: 'border-transparent bg-red-100 text-red-800',
}

export function OutboxStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(OUTBOX_STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

const DELIVERY_STATUS_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  SENT: 'border-transparent bg-sky-100 text-sky-800',
  DELIVERED: 'border-transparent bg-emerald-100 text-emerald-700',
  FAILED: 'border-transparent bg-red-100 text-red-800',
}

export function DeliveryStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(DELIVERY_STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

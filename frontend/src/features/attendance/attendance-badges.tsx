import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const SESSION_STYLES: Record<string, string> = {
  OPEN: 'border-transparent bg-amber-100 text-amber-800',
  SUBMITTED: 'border-transparent bg-sky-100 text-sky-800',
  LOCKED: 'border-transparent bg-slate-200 text-slate-700',
}

export function SessionStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        SESSION_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase()}
    </Badge>
  )
}

const ATTENDANCE_STYLES: Record<string, string> = {
  PRESENT: 'border-transparent bg-emerald-100 text-emerald-700',
  ABSENT: 'border-transparent bg-red-100 text-red-800',
  LATE: 'border-transparent bg-amber-100 text-amber-800',
  EXCUSED: 'border-transparent bg-sky-100 text-sky-800',
  HALF_DAY: 'border-transparent bg-violet-100 text-violet-800',
}

export function AttendanceStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        ATTENDANCE_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase().replaceAll('_', ' ')}
    </Badge>
  )
}

const CORRECTION_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-emerald-100 text-emerald-700',
  REJECTED: 'border-transparent bg-red-100 text-red-800',
}

export function CorrectionStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        CORRECTION_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase()}
    </Badge>
  )
}

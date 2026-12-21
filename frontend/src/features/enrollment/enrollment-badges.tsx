import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const ENROLLMENT_STYLES: Record<string, string> = {
  ENROLLED: 'border-transparent bg-emerald-100 text-emerald-700',
  COMPLETED: 'border-transparent bg-slate-100 text-slate-700',
  WITHDRAWN: 'border-transparent bg-amber-100 text-amber-800',
  TRANSFERRED: 'border-transparent bg-sky-100 text-sky-800',
}

export function EnrollmentStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        ENROLLMENT_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase()}
    </Badge>
  )
}

const PROMOTION_STYLES: Record<string, string> = {
  PROPOSED: 'border-transparent bg-amber-100 text-amber-800',
  APPROVED: 'border-transparent bg-emerald-100 text-emerald-700',
  REJECTED: 'border-transparent bg-red-100 text-red-800',
}

export function PromotionStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        PROMOTION_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase()}
    </Badge>
  )
}

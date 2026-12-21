import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const STATUS_STYLES: Record<string, string> = {
  PLANNED: 'border-transparent bg-slate-100 text-slate-700',
  ACTIVE: 'border-transparent bg-emerald-100 text-emerald-700',
  CLOSED: 'border-transparent bg-slate-200 text-slate-600',
  AVAILABLE: 'border-transparent bg-emerald-100 text-emerald-700',
  MAINTENANCE: 'border-transparent bg-amber-100 text-amber-800',
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(
        'capitalize',
        STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground',
      )}
    >
      {status.toLowerCase()}
    </Badge>
  )
}

import { Badge } from '@/components/ui/badge'
import { formatEnumLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const STATUS_STYLES: Record<string, string> = {
  ACTIVE: 'border-transparent bg-emerald-100 text-emerald-700',
  INACTIVE: 'border-transparent bg-slate-100 text-slate-700',
  ARCHIVED: 'border-transparent bg-slate-200 text-slate-600',
  ON_LEAVE: 'border-transparent bg-amber-100 text-amber-800',
  SUSPENDED: 'border-transparent bg-red-100 text-red-700',
  TERMINATED: 'border-transparent bg-slate-200 text-slate-600',
}

export function RecordStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

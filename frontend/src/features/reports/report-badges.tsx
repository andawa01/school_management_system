import { Badge } from '@/components/ui/badge'
import { formatEnumLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const EXPORT_STATUS_STYLES: Record<string, string> = {
  PENDING: 'border-transparent bg-amber-100 text-amber-800',
  PROCESSING: 'border-transparent bg-sky-100 text-sky-800',
  COMPLETED: 'border-transparent bg-emerald-100 text-emerald-700',
  FAILED: 'border-transparent bg-red-100 text-red-800',
  EXPIRED: 'border-transparent bg-slate-200 text-slate-600',
}

export function ExportStatusBadge({ status }: { status: string }) {
  return (
    <Badge
      variant="outline"
      className={cn(EXPORT_STATUS_STYLES[status] ?? 'bg-muted text-muted-foreground')}
    >
      {formatEnumLabel(status)}
    </Badge>
  )
}

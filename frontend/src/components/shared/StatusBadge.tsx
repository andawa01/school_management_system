import { cn } from '@/lib/utils'
import { formatEnumLabel } from '@/lib/format'

const EMERALD = 'bg-emerald-50 text-emerald-600'
const AMBER = 'bg-amber-50 text-amber-700'
const RED = 'bg-red-50 text-red-600'
const SKY = 'bg-brand-blue/10 text-brand-blue'
const SLATE = 'bg-slate-100 text-slate-600'

const TONES: Record<string, string> = {
  active: EMERALD,
  succeeded: EMERALD,
  completed: EMERALD,
  processed: EMERALD,
  resolved: EMERALD,
  paid: EMERALD,
  published: EMERALD,
  present: EMERALD,
  pending: AMBER,
  'needs response': AMBER,
  partially_reversed: AMBER,
  partially_paid: AMBER,
  on_leave: AMBER,
  late: AMBER,
  failed: RED,
  lost: RED,
  rejected: RED,
  reversed: RED,
  overdue: RED,
  suspended: RED,
  absent: RED,
  open: SLATE,
  test: SLATE,
  draft: SLATE,
  void: SLATE,
  cancelled: SLATE,
  archived: SLATE,
  inactive: SLATE,
  terminated: SLATE,
  approved: SKY,
  issued: SKY,
  submitted: SKY,
  locked: SKY,
}

function toneFor(status: string) {
  const key = status.trim().toLowerCase().replace(/\s+/g, ' ')
  return TONES[key] ?? TONES[key.replace(/_/g, ' ')] ?? SLATE
}

export function StatusBadge({
  status,
  label,
  className,
}: {
  status: string
  label?: string
  className?: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold',
        toneFor(status),
        className,
      )}
    >
      {label ?? formatEnumLabel(status)}
    </span>
  )
}

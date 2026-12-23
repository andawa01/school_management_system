import { cn } from '@/lib/utils'
import { formatEnumLabel } from '@/lib/format'

const TONES: Record<string, string> = {
  active: 'bg-emerald-50 text-emerald-600',
  succeeded: 'bg-emerald-50 text-emerald-600',
  completed: 'bg-emerald-50 text-emerald-600',
  processed: 'bg-emerald-50 text-emerald-600',
  resolved: 'bg-emerald-50 text-emerald-600',
  pending: 'bg-amber-50 text-amber-700',
  'needs response': 'bg-amber-50 text-amber-700',
  partially_reversed: 'bg-amber-50 text-amber-700',
  failed: 'bg-red-50 text-red-600',
  lost: 'bg-red-50 text-red-600',
  rejected: 'bg-red-50 text-red-600',
  reversed: 'bg-red-50 text-red-600',
  open: 'bg-slate-100 text-slate-600',
  test: 'bg-slate-100 text-slate-600',
  approved: 'bg-sky-50 text-sky-600',
}

function toneFor(status: string) {
  const key = status.trim().toLowerCase().replace(/\s+/g, ' ')
  return TONES[key] ?? TONES[key.replace(/_/g, ' ')] ?? TONES.open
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

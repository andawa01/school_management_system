import { Eye, MoreHorizontal, Pencil } from 'lucide-react'

import { cn } from '@/lib/utils'

const buttonClass =
  'inline-flex h-7 w-7 items-center justify-center rounded-md border border-slate-200 bg-white text-slate-600 transition-colors hover:border-brand-blue/40 hover:bg-brand-blue/5 hover:text-brand-blue focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-blue/40'

export interface RowActionsProps {
  onView?: () => void
  onEdit?: () => void
  onMore?: () => void
  viewLabel?: string
  editLabel?: string
  moreLabel?: string
  readOnly?: boolean
  className?: string
}

export function RowActions({
  onView,
  onEdit,
  onMore,
  viewLabel = 'View details',
  editLabel = 'Edit',
  moreLabel = 'More actions',
  readOnly = false,
  className,
}: RowActionsProps) {
  return (
    <div className={cn('flex items-center justify-end gap-1.5', className)}>
      {onView ? (
        <button
          type="button"
          className={buttonClass}
          onClick={onView}
          aria-label={viewLabel}
          title={viewLabel}
        >
          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      ) : null}
      {!readOnly && onEdit ? (
        <button
          type="button"
          className={buttonClass}
          onClick={onEdit}
          aria-label={editLabel}
          title={editLabel}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      ) : null}
      {onMore ? (
        <button
          type="button"
          className={buttonClass}
          onClick={onMore}
          aria-label={moreLabel}
          title={moreLabel}
        >
          <MoreHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      ) : null}
    </div>
  )
}

import type { components } from '@/api/schema'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

import { DAY_NAMES, formatTime } from './timetable-format'

type TimetableSlotView = components['schemas']['TimetableSlotView']

function formatPeriod(slot: TimetableSlotView): string {
  const end = slot.effective_to !== null ? ` to ${slot.effective_to}` : ' onward'
  return `${slot.effective_from}${end}`
}

export function TimetableGrid({
  entries,
  mode,
  emptyMessage = 'No lessons on this date.',
}: {
  entries: TimetableSlotView[]
  mode: 'class' | 'teacher'
  emptyMessage?: string
}) {
  const sorted = [...entries].sort((a, b) => a.start_time.localeCompare(b.start_time))

  return (
    <div className="space-y-3">
      {entries.length === 0 ? (
        <p className="text-sm text-muted-foreground">{emptyMessage}</p>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {DAY_NAMES.map((dayName, index) => {
          const dayNumber = index + 1
          const lessons = sorted.filter((slot) => slot.day_of_week === dayNumber)
          return (
            <Card key={dayName} className="gap-3 py-4">
              <CardHeader className="px-4">
                <CardTitle className="text-sm font-semibold">{dayName}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 px-4">
                {lessons.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No lessons</p>
                ) : (
                  lessons.map((slot) => (
                    <div
                      key={slot.slot_id}
                      className="space-y-0.5 rounded-md border bg-muted/40 p-2"
                    >
                      <p className="text-xs font-medium">
                        {formatTime(slot.start_time)}–{formatTime(slot.end_time)}
                      </p>
                      <p className="text-sm font-medium">{slot.subject_name}</p>
                      <p className="text-xs text-muted-foreground">
                        {mode === 'class' ? slot.staff_name : slot.class_section_name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Room: {slot.room_name ?? 'Not set'}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatPeriod(slot)}
                      </p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          )
        })}
      </div>
    </div>
  )
}

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { personName } from '@/features/people/person-form'
import { todayIsoDate } from '@/lib/format'

import { useStaffList } from '@/features/enrollment/lookups'

import { TimetableGrid } from './timetable-grid'

type TimetableSlotView = components['schemas']['TimetableSlotView']
type AcademicYear = components['schemas']['AcademicYearResponse']

export function TeacherTimetableTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const [staffId, setStaffId] = useState('')
  const [date, setDate] = useState(todayIsoDate())

  const staffQuery = useStaffList(canManage)
  const staff = staffQuery.data ?? []

  const entriesQuery = useQuery({
    queryKey: ['timetable', 'teacher', year.id, canManage ? staffId : 'self', date],
    queryFn: async () => {
      if (canManage) {
        const { data } = await api.GET('/api/v1/timetable/teachers/{staff_id}', {
          params: {
            path: { staff_id: staffId },
            query: { academic_year_id: year.id, on_date: date },
          },
        })
        return data ?? []
      }
      const { data } = await api.GET('/api/v1/timetable', {
        params: {
          query: { academic_year_id: year.id, on_date: date },
        },
      })
      return data ?? []
    },
    enabled: canManage ? staffId !== '' : true,
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>Teacher timetable · {year.name}</CardTitle>
        <CardDescription>
          {canManage
            ? 'Choose a teacher to view their weekly timetable on a date.'
            : 'Your weekly timetable on a date. Teachers can only view their own timetable.'}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          {canManage ? (
            <Select
              aria-label="Choose a teacher"
              className="sm:w-72"
              value={staffId}
              onChange={(event) => setStaffId(event.target.value)}
            >
              <option value="">
                {staffQuery.isLoading ? 'Loading staff...' : 'Choose a teacher'}
              </option>
              {staff.map((member) => (
                <option key={member.id} value={member.id}>
                  {personName(member.person)} · {member.employee_number}
                </option>
              ))}
            </Select>
          ) : null}
          <div className="flex items-center gap-2">
            <label
              htmlFor="timetable-teacher-date"
              className="text-sm text-muted-foreground"
            >
              Date
            </label>
            <Input
              id="timetable-teacher-date"
              type="date"
              value={date}
              onChange={(event) => {
                if (event.target.value) {
                  setDate(event.target.value)
                }
              }}
              className="w-40"
            />
          </div>
        </div>

        {canManage && staffQuery.error ? (
          <Alert variant="destructive">
            <AlertDescription>
              Could not load staff: {getErrorMessage(staffQuery.error)}
            </AlertDescription>
          </Alert>
        ) : null}

        {canManage && staffId === '' ? (
          <p className="text-sm text-muted-foreground">
            Choose a teacher to see their timetable.
          </p>
        ) : (
          <div>
            {entriesQuery.error ? (
              <Alert variant="destructive" className="mb-3">
                <AlertDescription>
                  {getErrorMessage(entriesQuery.error)}
                </AlertDescription>
              </Alert>
            ) : null}
            <TimetableGrid
              entries={(entriesQuery.data ?? []) as TimetableSlotView[]}
              mode="teacher"
              emptyMessage={
                entriesQuery.isLoading
                  ? 'Loading timetable...'
                  : 'No lessons for this teacher on this date.'
              }
            />
          </div>
        )}
      </CardContent>
    </Card>
  )
}

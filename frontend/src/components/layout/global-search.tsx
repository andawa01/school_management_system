import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { GraduationCap, Loader2, Search, UserRound } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { useAuth } from '@/features/auth/use-auth'
import { personName } from '@/features/people/person-form'

type Student = components['schemas']['StudentResponse']
type Staff = components['schemas']['StaffResponse']

const MIN_QUERY_LENGTH = 2
const RESULT_LIMIT = 5

export function GlobalSearch() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const permissions = user?.permissions ?? []
  const canSearchStudents = permissions.includes('students.read')
  const canSearchStaff = permissions.includes('staff.manage')

  const containerRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState('')
  const [debounced, setDebounced] = useState('')
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(query.trim())
    }, 250)
    return () => window.clearTimeout(timer)
  }, [query])

  useEffect(() => {
    function handlePointerDown(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [])

  const enabled =
    debounced.length >= MIN_QUERY_LENGTH && (canSearchStudents || canSearchStaff)

  const studentsQuery = useQuery({
    queryKey: ['global-search', 'students', debounced],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/students', {
        params: {
          query: {
            search: debounced,
          },
        },
      })
      return data ?? []
    },
    enabled: enabled && canSearchStudents,
    staleTime: 30_000,
  })

  const staffQuery = useQuery({
    queryKey: ['global-search', 'staff', debounced],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/staff', {
        params: {
          query: {
            search: debounced,
          },
        },
      })
      return data ?? []
    },
    enabled: enabled && canSearchStaff,
    staleTime: 30_000,
  })

  const students: Student[] = canSearchStudents
    ? (studentsQuery.data ?? []).slice(0, RESULT_LIMIT)
    : []
  const staff: Staff[] = canSearchStaff
    ? (staffQuery.data ?? []).slice(0, RESULT_LIMIT)
    : []
  const flatResults: { to: string }[] = [
    ...students.map((student) => ({ to: `/app/students/${student.id}` })),
    ...staff.map((member) => ({ to: `/app/staff/${member.id}` })),
  ]

  const isLoading =
    enabled &&
    ((canSearchStudents && studentsQuery.isLoading) ||
      (canSearchStaff && staffQuery.isLoading))

  const goTo = (to: string) => {
    setOpen(false)
    setQuery('')
    setDebounced('')
    navigate(to)
  }

  const hasPermission = canSearchStudents || canSearchStaff
  const trimmed = query.trim()

  return (
    <div
      ref={containerRef}
      className="relative hidden h-[38px] w-full max-w-[300px] items-center bg-[#F1F5F9] pl-3 pr-3 md:flex md:rounded-lg"
    >
      <form
        className="flex w-full items-center"
        onSubmit={(event) => {
          event.preventDefault()
          const first = flatResults[0]
          if (first) {
            goTo(first.to)
          }
        }}
      >
        <Search className="mr-2 h-4 w-4 shrink-0 text-[#64748B]" aria-hidden="true" />
        <input
          type="search"
          aria-label="Search"
          placeholder={
            hasPermission ? 'Search students or staff...' : 'Search anything...'
          }
          value={query}
          onChange={(event) => {
            setQuery(event.target.value)
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              setOpen(false)
            }
          }}
          autoComplete="off"
          className="w-full bg-transparent text-[13px] text-[#0F172A] placeholder-[#64748B] outline-none"
        />
      </form>

      {open && trimmed.length > 0 ? (
        <div className="absolute left-0 top-[44px] z-50 w-[340px] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
          {!hasPermission ? (
            <p className="px-4 py-3 text-sm text-slate-500">
              You do not have access to student or staff records.
            </p>
          ) : trimmed.length < MIN_QUERY_LENGTH ? (
            <p className="px-4 py-3 text-sm text-slate-500">
              Type at least {MIN_QUERY_LENGTH} characters to search.
            </p>
          ) : isLoading ? (
            <div className="flex items-center gap-2 px-4 py-3 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Searching...
            </div>
          ) : flatResults.length === 0 ? (
            <p className="px-4 py-3 text-sm text-slate-500">
              No matches for "{trimmed}".
            </p>
          ) : (
            <div className="max-h-80 overflow-y-auto py-1">
              {students.length > 0 ? (
                <div>
                  <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Students
                  </p>
                  {students.map((student) => (
                    <button
                      key={student.id}
                      type="button"
                      onClick={() => goTo(`/app/students/${student.id}`)}
                      className="flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-slate-50"
                    >
                      <GraduationCap
                        className="h-4 w-4 shrink-0 text-[#1665D8]"
                        aria-hidden="true"
                      />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-slate-900">
                          {personName(student.person)}
                        </span>
                        <span className="block truncate text-xs text-slate-500">
                          {student.admission_number}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              ) : null}

              {staff.length > 0 ? (
                <div>
                  <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Staff
                  </p>
                  {staff.map((member) => (
                    <button
                      key={member.id}
                      type="button"
                      onClick={() => goTo(`/app/staff/${member.id}`)}
                      className="flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-slate-50"
                    >
                      <UserRound
                        className="h-4 w-4 shrink-0 text-[#1665D8]"
                        aria-hidden="true"
                      />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-slate-900">
                          {personName(member.person)}
                        </span>
                        <span className="block truncate text-xs text-slate-500">
                          {member.employee_number}
                          {member.job_title ? ` · ${member.job_title}` : ''}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
          )}
        </div>
      ) : null}
    </div>
  )
}

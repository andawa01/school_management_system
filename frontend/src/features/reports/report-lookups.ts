import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'

export interface StudentReportFilters {
  status?: string
  search?: string
  academicYearId?: string
  classSectionId?: string
}

export function useDashboard() {
  return useQuery({
    queryKey: ['dashboard'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/dashboard')
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
  })
}

export function useStudentReport(filters: StudentReportFilters) {
  return useQuery({
    queryKey: ['reports', 'students', filters],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/students', {
        params: {
          query: {
            status: filters.status || undefined,
            search: filters.search || undefined,
            academic_year_id: filters.academicYearId || undefined,
            class_section_id: filters.classSectionId || undefined,
          },
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
  })
}

export interface AttendanceReportFilters {
  academicYearId: string
  academicTermId?: string
  classSectionId?: string
  studentId?: string
  fromDate?: string
  toDate?: string
}

export function useAttendanceReport(filters: AttendanceReportFilters) {
  return useQuery({
    queryKey: ['reports', 'attendance', filters],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/attendance', {
        params: {
          query: {
            academic_year_id: filters.academicYearId,
            academic_term_id: filters.academicTermId || undefined,
            class_section_id: filters.classSectionId || undefined,
            student_id: filters.studentId || undefined,
            from_date: filters.fromDate || undefined,
            to_date: filters.toDate || undefined,
          },
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(filters.academicYearId),
  })
}

export interface AcademicReportFilters {
  academicYearId?: string
  academicTermId?: string
  classSectionId?: string
  subjectId?: string
  studentId?: string
}

export function useAcademicReport(filters: AcademicReportFilters) {
  return useQuery({
    queryKey: ['reports', 'academic', filters],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/academic', {
        params: {
          query: {
            academic_year_id: filters.academicYearId || undefined,
            academic_term_id: filters.academicTermId || undefined,
            class_section_id: filters.classSectionId || undefined,
            subject_id: filters.subjectId || undefined,
            student_id: filters.studentId || undefined,
          },
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
  })
}

export interface StaffReportFilters {
  departmentId?: string
  employmentStatus?: string
  search?: string
}

export function useStaffReport(filters: StaffReportFilters) {
  return useQuery({
    queryKey: ['reports', 'staff', filters],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/staff', {
        params: {
          query: {
            department_id: filters.departmentId || undefined,
            employment_status: filters.employmentStatus || undefined,
            search: filters.search || undefined,
          },
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
  })
}

export function useReportExports() {
  return useQuery({
    queryKey: ['reports', 'exports'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/report-exports', {
        params: { query: { limit: 50, offset: 0 } },
      })
      return data ?? []
    },
    refetchInterval: (query) => {
      const rows = query.state.data
      if (!rows) {
        return false
      }
      const waiting = rows.some(
        (row) => row.status === 'PENDING' || row.status === 'PROCESSING',
      )
      return waiting ? 4000 : false
    },
  })
}

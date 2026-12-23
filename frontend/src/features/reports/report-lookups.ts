import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import { PAGE_SIZE, totalFromResponse } from '@/api/pagination'

export interface StudentReportFilters {
  status?: string
  search?: string
  academicYearId?: string
  classSectionId?: string
  page?: number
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
            page: filters.page ?? 1,
            page_size: PAGE_SIZE,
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
  search?: string
  page?: number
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
            search: filters.search || undefined,
            page: filters.page ?? 1,
            page_size: PAGE_SIZE,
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
  search?: string
  page?: number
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
            search: filters.search || undefined,
            page: filters.page ?? 1,
            page_size: PAGE_SIZE,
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
  page?: number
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
            page: filters.page ?? 1,
            page_size: PAGE_SIZE,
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

export function useReportExports(
  filters: { search?: string; page?: number } = {},
) {
  const { search, page = 1 } = filters
  return useQuery({
    queryKey: ['reports', 'exports', search ?? '', page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/report-exports', {
        params: {
          query: {
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    refetchInterval: (query) => {
      const data = query.state.data
      if (!data) {
        return false
      }
      const waiting = data.items.some(
        (row) => row.status === 'PENDING' || row.status === 'PROCESSING',
      )
      return waiting ? 4000 : false
    },
  })
}

import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import type { components } from '@/api/schema'
import { personName } from '@/features/people/person-form'

type ClassSection = components['schemas']['ClassSectionResponse']
type GradeLevel = components['schemas']['GradeLevelResponse']
type Staff = components['schemas']['StaffResponse']
type Student = components['schemas']['StudentResponse']

export function useAcademicYears() {
  return useQuery({
    queryKey: ['academics', 'years'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/academic-years')
      return data ?? []
    },
  })
}

export function useClassSections() {
  return useQuery({
    queryKey: ['academics', 'class-sections'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/class-sections')
      return data ?? []
    },
  })
}

export function useClassSectionNames() {
  const sectionsQuery = useClassSections()
  const gradesQuery = useQuery({
    queryKey: ['academics', 'grade-levels'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grade-levels')
      return data ?? []
    },
  })

  const names = new Map<string, string>()
  const grades = gradesQuery.data ?? []
  for (const section of sectionsQuery.data ?? []) {
    names.set(section.id, sectionLabel(section, grades))
  }

  return { names, isLoading: sectionsQuery.isLoading || gradesQuery.isLoading }
}

export function sectionLabel(section: ClassSection, grades: GradeLevel[]): string {
  const grade = grades.find((row) => row.id === section.grade_level_id)
  if (!grade || section.name.toLowerCase().includes(grade.name.toLowerCase())) {
    return section.name
  }
  return `${grade.name} · ${section.name}`
}

export function useStudentsList() {
  return useQuery({
    queryKey: ['students', 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/students', {
        params: { query: {} },
      })
      return data ?? []
    },
  })
}

export function useStaffList(enabled = true) {
  return useQuery({
    queryKey: ['staff', 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/staff', {
        params: { query: {} },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useSubjectsList(enabled = true) {
  return useQuery({
    queryKey: ['academics', 'subjects'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/subjects')
      return data ?? []
    },
    enabled,
  })
}

export function useRoomsList(enabled = true) {
  return useQuery({
    queryKey: ['academics', 'rooms'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/rooms')
      return data ?? []
    },
    enabled,
  })
}

export function studentLabel(
  students: Student[] | undefined,
  studentId: string,
  fallback = 'Unknown student',
): string {
  const student = students?.find((row) => row.id === studentId)
  if (!student) {
    return fallback
  }
  return `${personName(student.person)} (${student.admission_number})`
}

export function staffName(
  staff: Staff[] | undefined,
  staffId: string,
  fallback = 'Unknown staff member',
): string {
  const member = staff?.find((row) => row.id === staffId)
  return member ? personName(member.person) : fallback
}

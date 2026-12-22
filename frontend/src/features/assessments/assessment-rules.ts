import type { components } from '@/api/schema'
import { formatEnumLabel } from '@/lib/format'

type GradingScaleLevel = components['schemas']['GradingScaleLevelResponse']

export const ASSESSMENT_TYPE_VALUES = [
  'CAT',
  'MIDTERM',
  'ENDTERM',
  'ASSIGNMENT',
  'PRACTICAL',
] as const

export const ASSESSMENT_OPERATIONAL_STATUS_VALUES = [
  'OPEN',
  'CLOSED',
  'CANCELLED',
] as const

export const ASSESSMENT_WORKFLOW_STATUS_VALUES = [
  'NOT_SUBMITTED',
  'SUBMITTED',
  'RETURNED',
  'APPROVED',
  'PUBLISHED',
] as const

const ASSESSMENT_TYPE_LABELS: Record<string, string> = {
  CAT: 'CAT',
  MIDTERM: 'Midterm',
  ENDTERM: 'End term',
  ASSIGNMENT: 'Assignment',
  PRACTICAL: 'Practical',
}

export function formatAssessmentType(value: string): string {
  return ASSESSMENT_TYPE_LABELS[value] ?? formatEnumLabel(value)
}

/** Whole percentage, rounded up at .5, like the backend grade lookup. */
export function percentageForMarks(marks: number, maximumMarks: number): number {
  if (maximumMarks <= 0) {
    return 0
  }
  return Math.round((marks * 100) / maximumMarks)
}

/** Preview the grade and points from the grading scale ranges. */
export function gradePreview(
  levels: GradingScaleLevel[],
  marks: number,
  maximumMarks: number,
): { grade: string; points: number } | null {
  if (levels.length === 0 || maximumMarks <= 0) {
    return null
  }
  const percentage = percentageForMarks(marks, maximumMarks)
  const level = levels.find(
    (row) =>
      row.minimum_percentage <= percentage && percentage <= row.maximum_percentage,
  )
  return level ? { grade: level.grade, points: level.points } : null
}

/** The backend only lets a school admin or head teacher review results. */
export function isReviewRole(user: { roles: string[] }): boolean {
  return user.roles.includes('SCHOOL_ADMIN') || user.roles.includes('HEAD_TEACHER')
}

export function canReviewAssessment(
  user: { id: string; roles: string[]; permissions: string[] },
  submittedBy: string | null,
): boolean {
  if (!isReviewRole(user) || !user.permissions.includes('results.review')) {
    return false
  }
  return submittedBy !== user.id
}

export function canReviewResultCorrection(
  user: { id: string; roles: string[]; permissions: string[] },
  requestedBy: string,
): boolean {
  if (!isReviewRole(user) || !user.permissions.includes('results.correct.approve')) {
    return false
  }
  return requestedBy !== user.id
}

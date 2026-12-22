import { formatEnumLabel } from '@/lib/format'

export const STUDENT_STATUS_VALUES = ['ACTIVE', 'INACTIVE', 'ARCHIVED'] as const

export const STAFF_EMPLOYMENT_STATUS_VALUES = [
  'ACTIVE',
  'ON_LEAVE',
  'SUSPENDED',
  'TERMINATED',
] as const

export const EXPORT_FORMAT_VALUES = ['PDF', 'XLSX', 'CSV'] as const
export type ExportFormat = (typeof EXPORT_FORMAT_VALUES)[number]

export const REPORT_TYPE_VALUES = [
  'STUDENT_SUMMARY',
  'ATTENDANCE_SUMMARY',
  'ACADEMIC_SUMMARY',
  'REPORT_CARD',
  'FINANCIAL_SUMMARY',
  'STAFF_SUMMARY',
] as const
export type ReportType = (typeof REPORT_TYPE_VALUES)[number]

export const REPORT_TYPE_LABELS: Record<ReportType, string> = {
  STUDENT_SUMMARY: 'Student report',
  ATTENDANCE_SUMMARY: 'Attendance report',
  ACADEMIC_SUMMARY: 'Academic report',
  REPORT_CARD: 'Report card',
  FINANCIAL_SUMMARY: 'Financial report',
  STAFF_SUMMARY: 'Staff report',
}

export const REPORT_TYPE_PERMISSIONS: Record<ReportType, string> = {
  STUDENT_SUMMARY: 'students.read',
  ATTENDANCE_SUMMARY: 'attendance.read',
  ACADEMIC_SUMMARY: 'reports.academic.read',
  REPORT_CARD: 'reports.academic.read',
  FINANCIAL_SUMMARY: 'reports.financial.read',
  STAFF_SUMMARY: 'staff.manage',
}

export const FINANCIAL_SECTION_VALUES = [
  'student_balances',
  'invoice_statements',
  'collections',
  'outstanding_balances',
  'payment_reconciliation',
] as const
export type FinancialSection = (typeof FINANCIAL_SECTION_VALUES)[number]

export const FINANCIAL_SECTION_LABELS: Record<FinancialSection, string> = {
  student_balances: 'Student balances',
  invoice_statements: 'Invoice statements',
  collections: 'Collections',
  outstanding_balances: 'Outstanding balances',
  payment_reconciliation: 'Payment reconciliation',
}

export function reportTypeLabel(value: string): string {
  return REPORT_TYPE_LABELS[value as ReportType] ?? formatEnumLabel(value)
}

export function exportFilename(reportType: string, fileFormat: string, id: string) {
  return `${reportType.toLowerCase()}-${id}.${fileFormat.toLowerCase()}`
}

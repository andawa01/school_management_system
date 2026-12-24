import { lazy } from 'react'

export const LandingPage = lazy(() =>
  import('@/features/landing/landing-page').then((m) => ({ default: m.LandingPage })),
)
export const LoginPage = lazy(() =>
  import('@/features/auth/pages/login-page').then((m) => ({ default: m.LoginPage })),
)
export const ForgotPasswordPage = lazy(() =>
  import('@/features/auth/pages/forgot-password-page').then((m) => ({
    default: m.ForgotPasswordPage,
  })),
)
export const ResetPasswordPage = lazy(() =>
  import('@/features/auth/pages/reset-password-page').then((m) => ({
    default: m.ResetPasswordPage,
  })),
)
export const MfaPage = lazy(() =>
  import('@/features/auth/pages/mfa-page').then((m) => ({ default: m.MfaPage })),
)
export const DashboardPage = lazy(() =>
  import('@/features/reports/dashboard-page').then((m) => ({
    default: m.DashboardPage,
  })),
)
export const StudentsPage = lazy(() =>
  import('@/features/students/students-page').then((m) => ({
    default: m.StudentsPage,
  })),
)
export const StudentDetailPage = lazy(() =>
  import('@/features/students/student-detail-page').then((m) => ({
    default: m.StudentDetailPage,
  })),
)
export const GuardiansPage = lazy(() =>
  import('@/features/guardians/guardians-page').then((m) => ({
    default: m.GuardiansPage,
  })),
)
export const GuardianDetailPage = lazy(() =>
  import('@/features/guardians/guardian-detail-page').then((m) => ({
    default: m.GuardianDetailPage,
  })),
)
export const StaffPage = lazy(() =>
  import('@/features/staff/staff-page').then((m) => ({ default: m.StaffPage })),
)
export const StaffDetailPage = lazy(() =>
  import('@/features/staff/staff-detail-page').then((m) => ({
    default: m.StaffDetailPage,
  })),
)
export const AcademicsPage = lazy(() =>
  import('@/features/academics/academics-page').then((m) => ({
    default: m.AcademicsPage,
  })),
)
export const EnrollmentPage = lazy(() =>
  import('@/features/enrollment/enrollment-page').then((m) => ({
    default: m.EnrollmentPage,
  })),
)
export const TimetablePage = lazy(() =>
  import('@/features/timetable/timetable-page').then((m) => ({
    default: m.TimetablePage,
  })),
)
export const AttendancePage = lazy(() =>
  import('@/features/attendance/attendance-page').then((m) => ({
    default: m.AttendancePage,
  })),
)
export const AttendanceSessionPage = lazy(() =>
  import('@/features/attendance/attendance-session-page').then((m) => ({
    default: m.AttendanceSessionPage,
  })),
)
export const AssessmentsPage = lazy(() =>
  import('@/features/assessments/assessments-page').then((m) => ({
    default: m.AssessmentsPage,
  })),
)
export const AssessmentDetailPage = lazy(() =>
  import('@/features/assessments/assessment-detail-page').then((m) => ({
    default: m.AssessmentDetailPage,
  })),
)
export const ResultsPage = lazy(() =>
  import('@/features/results/results-page').then((m) => ({ default: m.ResultsPage })),
)
export const FinancePage = lazy(() =>
  import('@/features/finance/finance-page').then((m) => ({ default: m.FinancePage })),
)
export const InvoiceDetailPage = lazy(() =>
  import('@/features/finance/invoice-detail-page').then((m) => ({
    default: m.InvoiceDetailPage,
  })),
)
export const PaymentDetailPage = lazy(() =>
  import('@/features/finance/payment-detail-page').then((m) => ({
    default: m.PaymentDetailPage,
  })),
)
export const CommunicationsPage = lazy(() =>
  import('@/features/communications/communications-page').then((m) => ({
    default: m.CommunicationsPage,
  })),
)
export const DocumentsPage = lazy(() =>
  import('@/features/reports/documents-page').then((m) => ({
    default: m.DocumentsPage,
  })),
)
export const ReportsPage = lazy(() =>
  import('@/features/reports/reports-page').then((m) => ({ default: m.ReportsPage })),
)
export const SettingsPage = lazy(() =>
  import('@/features/settings/settings-page').then((m) => ({
    default: m.SettingsPage,
  })),
)
export const ProfilePage = lazy(() =>
  import('@/features/profile/profile-page').then((m) => ({
    default: m.ProfilePage,
  })),
)
export const NotFoundPage = lazy(() =>
  import('@/routes/not-found').then((m) => ({ default: m.NotFoundPage })),
)

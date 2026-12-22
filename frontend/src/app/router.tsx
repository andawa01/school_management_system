import { Navigate, Outlet, createBrowserRouter } from 'react-router-dom'

import { AppLayout } from '@/components/layout/app-layout'
import { AuthLayout } from '@/components/layout/auth-layout'
import { PlaceholderPage } from '@/components/placeholder-page'
import { AcademicsPage } from '@/features/academics/academics-page'
import { AssessmentDetailPage } from '@/features/assessments/assessment-detail-page'
import { AssessmentsPage } from '@/features/assessments/assessments-page'
import { AttendancePage } from '@/features/attendance/attendance-page'
import { AttendanceSessionPage } from '@/features/attendance/attendance-session-page'
import { ForgotPasswordPage } from '@/features/auth/pages/forgot-password-page'
import { LoginPage } from '@/features/auth/pages/login-page'
import { MfaPage } from '@/features/auth/pages/mfa-page'
import { ResetPasswordPage } from '@/features/auth/pages/reset-password-page'
import { GuestOnly, RequireAuth } from '@/features/auth/route-guards'
import { EnrollmentPage } from '@/features/enrollment/enrollment-page'
import { FinancePage } from '@/features/finance/finance-page'
import { InvoiceDetailPage } from '@/features/finance/invoice-detail-page'
import { PaymentDetailPage } from '@/features/finance/payment-detail-page'
import { GuardianDetailPage } from '@/features/guardians/guardian-detail-page'
import { GuardiansPage } from '@/features/guardians/guardians-page'
import { LandingPage } from '@/features/landing/landing-page'
import { ResultsPage } from '@/features/results/results-page'
import { SettingsPage } from '@/features/settings/settings-page'
import { StaffDetailPage } from '@/features/staff/staff-detail-page'
import { StaffPage } from '@/features/staff/staff-page'
import { StudentDetailPage } from '@/features/students/student-detail-page'
import { StudentsPage } from '@/features/students/students-page'
import { TimetablePage } from '@/features/timetable/timetable-page'
import { NotFoundPage } from '@/routes/not-found'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <LandingPage />,
  },
  {
    path: '/auth/login',
    element: (
      <GuestOnly>
        <LoginPage />
      </GuestOnly>
    ),
    handle: { crumb: 'Sign in' },
  },
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      { index: true, element: <Navigate to="/auth/login" replace /> },
      {
        path: 'forgot-password',
        element: (
          <GuestOnly>
            <ForgotPasswordPage />
          </GuestOnly>
        ),
        handle: { crumb: 'Forgot password' },
      },
      {
        path: 'reset-password',
        element: <ResetPasswordPage />,
        handle: { crumb: 'Reset password' },
      },
      {
        path: 'mfa',
        element: <MfaPage />,
        handle: { crumb: 'Verification' },
      },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      {
        path: '/app',
        element: <AppLayout />,
        children: [
          { index: true, element: <Navigate to="/app/dashboard" replace /> },
          {
            path: 'dashboard',
            element: (
              <PlaceholderPage
                title="Dashboard"
                description="Role-specific overview of the school."
                phase="F9"
              />
            ),
            handle: { crumb: 'Dashboard' },
          },
          {
            path: 'students',
            element: <Outlet />,
            handle: { crumb: 'Students' },
            children: [
              { index: true, element: <StudentsPage /> },
              {
                path: ':studentId',
                element: <StudentDetailPage />,
                handle: { crumb: 'Student details' },
              },
            ],
          },
          {
            path: 'guardians',
            element: <Outlet />,
            handle: { crumb: 'Guardians' },
            children: [
              { index: true, element: <GuardiansPage /> },
              {
                path: ':guardianId',
                element: <GuardianDetailPage />,
                handle: { crumb: 'Guardian details' },
              },
            ],
          },
          {
            path: 'staff',
            element: <Outlet />,
            handle: { crumb: 'Staff' },
            children: [
              { index: true, element: <StaffPage /> },
              {
                path: ':staffId',
                element: <StaffDetailPage />,
                handle: { crumb: 'Staff details' },
              },
            ],
          },
          {
            path: 'academics',
            element: <AcademicsPage />,
            handle: { crumb: 'Academics' },
          },
          {
            path: 'enrollment',
            element: <EnrollmentPage />,
            handle: { crumb: 'Enrollment' },
          },
          {
            path: 'timetable',
            element: <TimetablePage />,
            handle: { crumb: 'Timetable' },
          },
          {
            path: 'attendance',
            element: <Outlet />,
            handle: { crumb: 'Attendance' },
            children: [
              { index: true, element: <AttendancePage /> },
              {
                path: ':sessionId',
                element: <AttendanceSessionPage />,
                handle: { crumb: 'Attendance session' },
              },
            ],
          },
          {
            path: 'assessments',
            element: <Outlet />,
            handle: { crumb: 'Assessments' },
            children: [
              { index: true, element: <AssessmentsPage /> },
              {
                path: ':assessmentId',
                element: <AssessmentDetailPage />,
                handle: { crumb: 'Assessment details' },
              },
            ],
          },
          {
            path: 'results',
            element: <ResultsPage />,
            handle: { crumb: 'Results' },
          },
          {
            path: 'finance',
            element: <Outlet />,
            handle: { crumb: 'Finance' },
            children: [
              { index: true, element: <FinancePage /> },
              {
                path: 'invoices/:invoiceId',
                element: <InvoiceDetailPage />,
                handle: { crumb: 'Invoice details' },
              },
              {
                path: 'payments/:paymentId',
                element: <PaymentDetailPage />,
                handle: { crumb: 'Payment details' },
              },
            ],
          },
          {
            path: 'communications',
            element: (
              <PlaceholderPage
                title="Communications"
                description="Notifications, announcements and the academic calendar."
                phase="F8"
              />
            ),
            handle: { crumb: 'Communications' },
          },
          {
            path: 'documents',
            element: (
              <PlaceholderPage
                title="Documents"
                description="Student and staff documents."
                phase="F9"
              />
            ),
            handle: { crumb: 'Documents' },
          },
          {
            path: 'reports',
            element: (
              <PlaceholderPage
                title="Reports"
                description="Reports and exports for each module."
                phase="F9"
              />
            ),
            handle: { crumb: 'Reports' },
          },
          {
            path: 'settings',
            element: <SettingsPage />,
            handle: { crumb: 'Settings' },
          },
          {
            path: '*',
            element: <NotFoundPage />,
            handle: { crumb: 'Not found' },
          },
        ],
      },
    ],
  },
  {
    path: '*',
    element: <Navigate to="/" replace />,
  },
])

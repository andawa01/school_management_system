import { Navigate, createBrowserRouter } from 'react-router-dom'

import { AppLayout } from '@/components/layout/app-layout'
import { AuthLayout } from '@/components/layout/auth-layout'
import { PlaceholderPage } from '@/components/placeholder-page'
import { ForgotPasswordPage } from '@/features/auth/pages/forgot-password-page'
import { LoginPage } from '@/features/auth/pages/login-page'
import { MfaPage } from '@/features/auth/pages/mfa-page'
import { ResetPasswordPage } from '@/features/auth/pages/reset-password-page'
import { GuestOnly, RequireAuth } from '@/features/auth/route-guards'
import { LandingPage } from '@/features/landing/landing-page'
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
            element: (
              <PlaceholderPage
                title="Students"
                description="Student records, admissions and profiles."
                phase="F3"
              />
            ),
            handle: { crumb: 'Students' },
          },
          {
            path: 'guardians',
            element: (
              <PlaceholderPage
                title="Guardians"
                description="Guardian records and student relationships."
                phase="F3"
              />
            ),
            handle: { crumb: 'Guardians' },
          },
          {
            path: 'staff',
            element: (
              <PlaceholderPage
                title="Staff"
                description="Staff records and departments."
                phase="F3"
              />
            ),
            handle: { crumb: 'Staff' },
          },
          {
            path: 'academics',
            element: (
              <PlaceholderPage
                title="Academics"
                description="Academic years, terms, grades, classes, subjects and rooms."
                phase="F2"
              />
            ),
            handle: { crumb: 'Academics' },
          },
          {
            path: 'enrollment',
            element: (
              <PlaceholderPage
                title="Enrollment"
                description="Enrollments, class placements, transfers and promotion."
                phase="F4"
              />
            ),
            handle: { crumb: 'Enrollment' },
          },
          {
            path: 'timetable',
            element: (
              <PlaceholderPage
                title="Timetable"
                description="Class, teacher and room schedules."
                phase="F4"
              />
            ),
            handle: { crumb: 'Timetable' },
          },
          {
            path: 'attendance',
            element: (
              <PlaceholderPage
                title="Attendance"
                description="Full-day attendance and correction workflow."
                phase="F5"
              />
            ),
            handle: { crumb: 'Attendance' },
          },
          {
            path: 'assessments',
            element: (
              <PlaceholderPage
                title="Assessments"
                description="Assessment setup, marks entry, submission and review."
                phase="F6"
              />
            ),
            handle: { crumb: 'Assessments' },
          },
          {
            path: 'results',
            element: (
              <PlaceholderPage
                title="Results"
                description="Grading, publication, corrections and report cards."
                phase="F6"
              />
            ),
            handle: { crumb: 'Results' },
          },
          {
            path: 'finance',
            element: (
              <PlaceholderPage
                title="Finance"
                description="Fees, invoices, payments, refunds and reconciliation."
                phase="F7"
              />
            ),
            handle: { crumb: 'Finance' },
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
            element: (
              <PlaceholderPage
                title="Settings"
                description="School profile and system settings."
                phase="F2"
              />
            ),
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

import { Suspense, type ReactNode } from 'react'
import { Navigate, Outlet, createBrowserRouter } from 'react-router-dom'

import { AppLayout } from '@/components/layout/app-layout'
import { AuthLayout } from '@/components/layout/auth-layout'
import { RouteErrorPage } from '@/components/layout/route-error-page'
import { RouteFallback } from '@/components/layout/route-fallback'
import { GuestOnly, RequireAuth } from '@/features/auth/route-guards'
import {
  LandingPage,
  LoginPage,
  ForgotPasswordPage,
  ResetPasswordPage,
  MfaPage,
  DashboardPage,
  StudentsPage,
  StudentDetailPage,
  GuardiansPage,
  GuardianDetailPage,
  StaffPage,
  StaffDetailPage,
  AcademicsPage,
  EnrollmentPage,
  TimetablePage,
  AttendancePage,
  AttendanceSessionPage,
  AssessmentsPage,
  AssessmentDetailPage,
  ResultsPage,
  FinancePage,
  InvoiceDetailPage,
  PaymentDetailPage,
  CommunicationsPage,
  DocumentsPage,
  ReportsPage,
  SettingsPage,
  ProfilePage,
  NotFoundPage,
} from '@/app/lazy-pages'

function page(element: ReactNode) {
  return <Suspense fallback={<RouteFallback />}>{element}</Suspense>
}

export const router = createBrowserRouter([
  {
    element: (
      <Suspense fallback={<RouteFallback />}>
        <Outlet />
      </Suspense>
    ),
    errorElement: <RouteErrorPage />,
    children: [
      {
        path: '/',
        element: page(<LandingPage />),
      },
      {
        path: '/auth/login',
        element: page(
          <GuestOnly>
            <LoginPage />
          </GuestOnly>,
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
            element: page(
              <GuestOnly>
                <ForgotPasswordPage />
              </GuestOnly>,
            ),
            handle: { crumb: 'Forgot password' },
          },
          {
            path: 'reset-password',
            element: page(<ResetPasswordPage />),
            handle: { crumb: 'Reset password' },
          },
          {
            path: 'mfa',
            element: page(<MfaPage />),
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
                element: page(<DashboardPage />),
                handle: { crumb: 'Dashboard' },
              },
              {
                path: 'students',
                element: <Outlet />,
                handle: { crumb: 'Students' },
                children: [
                  { index: true, element: page(<StudentsPage />) },
                  {
                    path: ':studentId',
                    element: page(<StudentDetailPage />),
                    handle: { crumb: 'Student details' },
                  },
                ],
              },
              {
                path: 'guardians',
                element: <Outlet />,
                handle: { crumb: 'Guardians' },
                children: [
                  { index: true, element: page(<GuardiansPage />) },
                  {
                    path: ':guardianId',
                    element: page(<GuardianDetailPage />),
                    handle: { crumb: 'Guardian details' },
                  },
                ],
              },
              {
                path: 'staff',
                element: <Outlet />,
                handle: { crumb: 'Staff' },
                children: [
                  { index: true, element: page(<StaffPage />) },
                  {
                    path: ':staffId',
                    element: page(<StaffDetailPage />),
                    handle: { crumb: 'Staff details' },
                  },
                ],
              },
              {
                path: 'academics',
                element: page(<AcademicsPage />),
                handle: { crumb: 'Academics' },
              },
              {
                path: 'enrollment',
                element: page(<EnrollmentPage />),
                handle: { crumb: 'Enrollment' },
              },
              {
                path: 'timetable',
                element: page(<TimetablePage />),
                handle: { crumb: 'Timetable' },
              },
              {
                path: 'attendance',
                element: <Outlet />,
                handle: { crumb: 'Attendance' },
                children: [
                  { index: true, element: page(<AttendancePage />) },
                  {
                    path: ':sessionId',
                    element: page(<AttendanceSessionPage />),
                    handle: { crumb: 'Attendance session' },
                  },
                ],
              },
              {
                path: 'assessments',
                element: <Outlet />,
                handle: { crumb: 'Assessments' },
                children: [
                  { index: true, element: page(<AssessmentsPage />) },
                  {
                    path: ':assessmentId',
                    element: page(<AssessmentDetailPage />),
                    handle: { crumb: 'Assessment details' },
                  },
                ],
              },
              {
                path: 'results',
                element: page(<ResultsPage />),
                handle: { crumb: 'Results' },
              },
              {
                path: 'finance',
                element: <Outlet />,
                handle: { crumb: 'Finance' },
                children: [
                  { index: true, element: page(<FinancePage />) },
                  {
                    path: 'invoices/:invoiceId',
                    element: page(<InvoiceDetailPage />),
                    handle: { crumb: 'Invoice details' },
                  },
                  {
                    path: 'payments/:paymentId',
                    element: page(<PaymentDetailPage />),
                    handle: { crumb: 'Payment details' },
                  },
                ],
              },
              {
                path: 'communications',
                element: page(<CommunicationsPage />),
                handle: { crumb: 'Communications' },
              },
              {
                path: 'documents',
                element: page(<DocumentsPage />),
                handle: { crumb: 'Documents' },
              },
              {
                path: 'reports',
                element: page(<ReportsPage />),
                handle: { crumb: 'Reports' },
              },
              {
                path: 'settings',
                element: page(<SettingsPage />),
                handle: { crumb: 'Settings' },
              },
              {
                path: 'profile',
                element: page(<ProfilePage />),
                handle: { crumb: 'My profile' },
              },
              {
                path: '*',
                element: page(<NotFoundPage />),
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
    ],
  },
])

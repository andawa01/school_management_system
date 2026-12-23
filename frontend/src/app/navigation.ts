import type { LucideIcon } from 'lucide-react'
import {
  Award,
  BarChart3,
  BookOpen,
  Briefcase,
  CalendarCheck,
  CalendarDays,
  ClipboardList,
  FileText,
  FolderOpen,
  GraduationCap,
  LayoutDashboard,
  Megaphone,
  Settings,
  Users,
  Wallet,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** The item is shown when the user has at least one of these permissions. */
  permissions?: string[]
}

export interface NavSection {
  label: string
  items: NavItem[]
}

export const navSections: NavSection[] = [
  {
    label: 'Overview',
    items: [{ to: '/app/dashboard', label: 'Dashboard', icon: LayoutDashboard }],
  },
  {
    label: 'Academics',
    items: [
      {
        to: '/app/students',
        label: 'Students',
        icon: GraduationCap,
        permissions: ['students.read'],
      },
      {
        to: '/app/guardians',
        label: 'Guardians',
        icon: Users,
        permissions: ['students.read'],
      },
      {
        to: '/app/staff',
        label: 'Staff',
        icon: Briefcase,
        permissions: ['staff.manage'],
      },
      { to: '/app/academics', label: 'Academics', icon: BookOpen },
      {
        to: '/app/enrollment',
        label: 'Enrollment',
        icon: ClipboardList,
        permissions: ['enrollments.read'],
      },
      {
        to: '/app/timetable',
        label: 'Timetable',
        icon: CalendarDays,
        permissions: ['timetable.read'],
      },
      {
        to: '/app/attendance',
        label: 'Attendance',
        icon: CalendarCheck,
        permissions: ['attendance.read'],
      },
      {
        to: '/app/assessments',
        label: 'Assessments',
        icon: FileText,
        permissions: ['assessments.create', 'results.enter', 'results.review'],
      },
      {
        to: '/app/results',
        label: 'Results',
        icon: Award,
        permissions: [
          'results.enter',
          'results.submit',
          'results.review',
          'results.publish',
          'results.correct.request',
          'results.correct.approve',
        ],
      },
    ],
  },
  {
    label: 'Operations',
    items: [
      {
        to: '/app/finance',
        label: 'Finance',
        icon: Wallet,
        permissions: ['finance.read'],
      },
      {
        to: '/app/communications',
        label: 'Communications',
        icon: Megaphone,
        permissions: [
          'notifications.read',
          'announcements.read',
          'academic_events.read',
        ],
      },
      {
        to: '/app/documents',
        label: 'Documents',
        icon: FolderOpen,
        permissions: ['students.read', 'staff.manage'],
      },
      {
        to: '/app/reports',
        label: 'Reports',
        icon: BarChart3,
        permissions: [
          'students.read',
          'attendance.read',
          'staff.manage',
          'reports.academic.read',
          'reports.financial.read',
          'reports.export',
        ],
      },
    ],
  },
  {
    label: 'System',
    items: [
      {
        to: '/app/settings',
        label: 'Settings',
        icon: Settings,
        permissions: ['settings.manage'],
      },
    ],
  },
]

export function getNavSections(permissions: string[]): NavSection[] {
  const allowed = new Set(permissions)
  return navSections
    .map((section) => ({
      ...section,
      items: section.items.filter(
        (item) =>
          !item.permissions ||
          item.permissions.some((permission) => allowed.has(permission)),
      ),
    }))
    .filter((section) => section.items.length > 0)
}

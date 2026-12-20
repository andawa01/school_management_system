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
      { to: '/app/students', label: 'Students', icon: GraduationCap },
      { to: '/app/guardians', label: 'Guardians', icon: Users },
      { to: '/app/staff', label: 'Staff', icon: Briefcase },
      { to: '/app/academics', label: 'Academics', icon: BookOpen },
      { to: '/app/enrollment', label: 'Enrollment', icon: ClipboardList },
      { to: '/app/timetable', label: 'Timetable', icon: CalendarDays },
      { to: '/app/attendance', label: 'Attendance', icon: CalendarCheck },
      { to: '/app/assessments', label: 'Assessments', icon: FileText },
      { to: '/app/results', label: 'Results', icon: Award },
    ],
  },
  {
    label: 'Operations',
    items: [
      { to: '/app/finance', label: 'Finance', icon: Wallet },
      { to: '/app/communications', label: 'Communications', icon: Megaphone },
      { to: '/app/documents', label: 'Documents', icon: FolderOpen },
      { to: '/app/reports', label: 'Reports', icon: BarChart3 },
    ],
  },
  {
    label: 'System',
    items: [{ to: '/app/settings', label: 'Settings', icon: Settings }],
  },
]

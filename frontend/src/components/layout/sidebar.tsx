import type { LucideIcon } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/features/auth/use-auth'
import {
  LayoutDashboard,
  Users,
  Briefcase,
  BookOpen,
  CalendarCheck,
  ClipboardCheck,
  Award,
  Wallet,
  Megaphone,
  FileText,
  Settings,
  LogOut,
} from 'lucide-react'

export interface SidebarProps {
  onNavigate?: () => void
}

type NavItem = {
  key: string
  label: string
  path: string
  Icon: LucideIcon
}

const navItems: NavItem[] = [
  {
    key: 'dashboard',
    label: 'Dashboard',
    path: '/app/dashboard',
    Icon: LayoutDashboard,
  },
  { key: 'students', label: 'Students', path: '/app/students', Icon: Users },
  { key: 'staff', label: 'Staff', path: '/app/staff', Icon: Briefcase },
  { key: 'academics', label: 'Academics', path: '/app/academics', Icon: BookOpen },
  {
    key: 'attendance',
    label: 'Attendance',
    path: '/app/attendance',
    Icon: CalendarCheck,
  },
  {
    key: 'assessments',
    label: 'Assessments',
    path: '/app/assessments',
    Icon: ClipboardCheck,
  },
  { key: 'results', label: 'Results', path: '/app/results', Icon: Award },
  { key: 'finance', label: 'Finance', path: '/app/finance', Icon: Wallet },
  {
    key: 'communications',
    label: 'Communications',
    path: '/app/communications',
    Icon: Megaphone,
  },
  { key: 'reports', label: 'Reports', path: '/app/reports', Icon: FileText },
  { key: 'settings', label: 'Settings', path: '/app/settings', Icon: Settings },
]

export function Sidebar({ onNavigate }: SidebarProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const { signOut } = useAuth()

  const activeItem =
    navItems.find(
      (item) =>
        location.pathname === item.path ||
        location.pathname.startsWith(item.path + '/'),
    )?.key ?? 'dashboard'

  const handleNavigate = (item: NavItem) => {
    navigate(item.path)
    onNavigate?.()
  }

  return (
    <aside className="fixed left-0 top-0 h-screen w-60 flex flex-col bg-[#0C2340] border-r border-sidebar-2 z-20">
      {/* Brand area – centered */}
      <div className="flex flex-col items-center pt-4">
        <div className="w-11 h-11 rounded-lg bg-[#F5F0EB] mb-2 flex items-center justify-center">
          <LayoutDashboard className="size-5 text-[#0C2340]" aria-hidden="true" />
        </div>
        <span className="text-white text-xs font-bold tracking-wide">Pinecrest</span>
        <span className="text-[#F5F0EB] text-xs">Academy</span>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-2 space-y-2">
        {navItems.map(({ key, label, path, Icon }) => {
          const isActive = activeItem === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => handleNavigate({ key, label, path, Icon })}
              className="flex items-center gap-3 rounded-md px-3 py-2 cursor-pointer"
              style={{
                color: isActive ? '#FFFFFF' : '#CBD5E1',
                background: isActive ? '#1665D8' : 'transparent',
                fontWeight: isActive ? '500' : 'medium',
                transition: 'color 0.2s, background 0.2s',
              }}
            >
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </button>
          )
        })}
      </nav>

      {/* Logout – pinned at bottom */}
      <div className="mt-auto pb-4">
        <button
          onClick={async () => {
            await signOut()
            navigate('/auth/login', { replace: true })
            onNavigate?.()
          }}
          className="flex items-center gap-3 rounded-md px-3 py-2 cursor-pointer"
          style={{
            color: '#CBD5E1',
            background: 'transparent',
            fontWeight: 'medium',
            transition: 'color 0.2s',
          }}
        >
          <LogOut className="size-4 shrink-0" aria-hidden="true" />
          <span>Logout</span>
        </button>
      </div>
    </aside>
  )
}

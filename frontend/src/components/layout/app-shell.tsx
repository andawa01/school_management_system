import { useState } from 'react'
import {
  Home,
  Users,
  User,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  BarChart3,
  Wallet,
  MessageSquare,
  FileText,
  Settings,
  LogOut,
  Menu,
  Search,
  ChevronDown,
  Bell,
} from 'lucide-react'

import { cn } from '@/lib/utils'

export interface AppShellProps {
  activeTab?: string
  onActiveTabChange?: (tab: string) => void
  searchPlaceholder?: string
  children?: React.ReactNode
}

const navItems: { label: string; Icon: React.ComponentType<{ className?: string }> }[] =
  [
    { label: 'Dashboard', Icon: Home },
    { label: 'Students', Icon: Users },
    { label: 'Staff', Icon: User },
    { label: 'Academics', Icon: BookOpen },
    { label: 'Attendance', Icon: CheckCircle2 },
    { label: 'Assessments', Icon: ClipboardCheck },
    { label: 'Results', Icon: BarChart3 },
    { label: 'Finance', Icon: Wallet },
    { label: 'Communications', Icon: MessageSquare },
    { label: 'Reports', Icon: FileText },
    { label: 'Settings', Icon: Settings },
  ]

export function AppShell({
  activeTab = 'Dashboard',
  onActiveTabChange,
  searchPlaceholder = 'Search anything...',
  children,
}: AppShellProps) {
  const [active, setActive] = useState(activeTab)

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#F4F7FA] font-sans">
      {/* Left Sidebar */}
      <aside className="w-[220px] h-full bg-[#0B2341] flex flex-col">
        {/* Brand block */}
        <div className="pt-5 pb-4 px-3 flex flex-col items-center">
          <svg
            width="42"
            height="42"
            viewBox="0 0 42 42"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            {/* gold laurel wreath */}
            <path
              d="M8 21 C8 12, 14 6, 21 6 C28 6, 34 12, 34 21"
              stroke="#D4AF37"
              strokeWidth="2"
              fill="none"
            />
            {/* navy/gold shield */}
            <path
              d="M21 8 L30 12 L30 26 C30 32, 21 38, 21 38 C21 38, 12 32, 12 26 L12 12 Z"
              fill="#0B2341"
              stroke="#D4AF37"
              strokeWidth="1.5"
            />
            {/* open book */}
            <path
              d="M15 18 L21 22 L27 18"
              stroke="#D4AF37"
              strokeWidth="1.5"
              fill="none"
            />
            <path
              d="M15 18 L15 26 L21 30 L27 26 L27 18"
              stroke="#D4AF37"
              strokeWidth="1.5"
              fill="none"
            />
            {/* tiny gold star on top */}
            <path
              d="M21 4 L22.5 7 L25.5 7 L23 9 L24 12 L21 10 L18 12 L19 9 L16.5 7 L19.5 7 Z"
              fill="#D4AF37"
            />
          </svg>
          <div className="mt-2 text-center text-[14px] font-bold leading-[1.15] text-white">
            <div>Pinecrest</div>
            <div>Academy</div>
          </div>
        </div>

        {/* Menu list */}
        <nav className="px-2.5 mt-1 flex flex-col gap-[4px]">
          {navItems.map(({ label, Icon }) => {
            const isActive = active === label
            return (
              <button
                key={label}
                type="button"
                onClick={() => {
                  setActive(label)
                  onActiveTabChange?.(label)
                }}
                className={cn(
                  'flex items-center gap-[10px] px-3 h-[32px] rounded-[6px] text-[12.5px] font-medium cursor-pointer transition-colors',
                  isActive
                    ? 'bg-[#1668E3] text-white font-semibold'
                    : 'text-[#D5E0EC] bg-transparent hover:bg-white/5',
                )}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {label}
              </button>
            )
          })}
        </nav>

        {/* Bottom pinned logout */}
        <div className="mt-auto pb-4 px-2.5">
          <button
            type="button"
            className="flex items-center gap-[10px] px-3 h-[32px] rounded-[6px] text-[12.5px] font-medium cursor-pointer transition-colors text-[#D5E0EC] bg-transparent hover:bg-white/5"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            Logout
          </button>
        </div>
      </aside>

      {/* Right side: navbar + main */}
      <div className="flex-1 flex flex-col">
        {/* Top navbar */}
        <header className="h-[56px] w-full bg-white flex items-center justify-between px-6 border-b border-slate-100">
          {/* Left group */}
          <div className="flex items-center gap-4">
            <button
              type="button"
              aria-label="Open navigation"
              className="flex items-center justify-center"
            >
              <Menu className="w-[18px] h-[18px] text-[#0F172A]" />
            </button>

            <div className="w-[290px] h-[34px] bg-[#F1F5F9] rounded-[6px] px-3 flex items-center gap-2">
              <Search className="w-[14px] h-[14px] text-[#64748B]" />
              <input
                type="text"
                placeholder={searchPlaceholder}
                className="text-[12.5px] text-[#0F172A] placeholder:text-[#64748B] bg-transparent outline-none w-full"
              />
            </div>
          </div>

          {/* Right group */}
          <div className="flex items-center gap-5">
            {/* Academic year selector */}
            <div className="flex items-center gap-1 cursor-pointer">
              <span className="text-[12.5px] font-semibold text-[#0B2341]">
                Academic Year: 2027
              </span>
              <ChevronDown className="w-[14px] h-[14px] text-[#0B2341]" />
            </div>

            {/* Notification bell */}
            <div className="relative cursor-pointer">
              <Bell className="w-[18px] h-[18px] text-[#0F172A]" />
              <span className="absolute -top-1 -right-1 w-[15px] h-[15px] rounded-full bg-[#EF4444] flex items-center justify-center text-[9px] font-bold text-white">
                3
              </span>
            </div>

            {/* User profile */}
            <div className="flex items-center gap-2 cursor-pointer">
              <div className="w-[32px] h-[32px] rounded-full bg-[#1668E3] text-white text-[11.5px] font-bold flex items-center justify-center">
                EA
              </div>
              <ChevronDown className="w-[14px] h-[14px] text-[#0F172A]" />
            </div>
          </div>
        </header>

        {/* Main content slot */}
        <main className="flex-1 overflow-y-auto p-6 bg-[#F4F7FA]">
          {children ?? (
            <div className="rounded border border-dashed border-slate-300 p-8 text-center text-slate-400">
              Main content placeholder
            </div>
          )}
        </main>
      </div>
    </div>
  )
}

export default AppShell

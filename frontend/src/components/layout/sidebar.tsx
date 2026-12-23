import { X } from 'lucide-react'
import { LogOut, LayoutDashboard } from 'lucide-react'
import { NavLink, useNavigate } from 'react-router-dom'

import { getNavSections } from '@/app/navigation'
import { useAuth } from '@/features/auth/use-auth'
import { cn } from '@/lib/utils'

export interface SidebarProps {
  onNavigate?: () => void
  onClose?: () => void
}

export function Sidebar({ onNavigate, onClose }: SidebarProps) {
  const navigate = useNavigate()
  const { user, signOut } = useAuth()
  const sections = getNavSections(user?.permissions ?? [])

  return (
    <div className="flex h-full w-full flex-col bg-[#0C2340] text-slate-200">
      {/* Brand area */}
      <div className="relative flex flex-col items-center px-3 pt-4">
        <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-lg bg-[#F5F0EB]">
          <LayoutDashboard className="size-5 text-[#0C2340]" aria-hidden="true" />
        </div>
        <span className="text-xs font-bold tracking-wide text-white">Pinecrest</span>
        <span className="text-xs text-[#F5F0EB]">Academy</span>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="absolute right-2 top-2 flex size-8 items-center justify-center rounded-md text-slate-300 hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <nav
        aria-label="Main navigation"
        className="flex-1 space-y-4 overflow-y-auto px-3 py-3"
      >
        {sections.map((section) => (
          <div key={section.label} className="space-y-1">
            <p className="px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              {section.label}
            </p>
            {section.items.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70',
                    isActive
                      ? 'bg-[#1665D8] font-medium text-white'
                      : 'font-medium text-[#CBD5E1] hover:bg-white/10 hover:text-white',
                  )
                }
              >
                <Icon className="size-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      {/* Logout */}
      <div className="mt-auto border-t border-white/10 p-3">
        <button
          type="button"
          onClick={async () => {
            await signOut()
            navigate('/', { replace: true })
            onNavigate?.()
          }}
          className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-[#CBD5E1] transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70"
        >
          <LogOut className="size-4 shrink-0" aria-hidden="true" />
          <span>Sign out</span>
        </button>
      </div>
    </div>
  )
}

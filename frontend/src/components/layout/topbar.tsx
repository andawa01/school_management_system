import { Menu, LogOut, UserRound } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'

import { GlobalSearch } from '@/components/layout/global-search'
import { NotificationMenu } from '@/components/layout/notification-menu'
import { Breadcrumbs } from '@/components/layout/breadcrumbs'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth } from '@/features/auth/use-auth'
import { useAcademicYears } from '@/features/enrollment/lookups'

export interface TopbarProps {
  onOpenNav?: () => void
}

function initialsFromName(fullName: string | null | undefined): string {
  const parts = (fullName ?? '').trim().split(/\s+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
  }
  return parts[0]?.slice(0, 2).toUpperCase() ?? ''
}

function initialsFromEmail(email: string | undefined): string {
  const local = (email ?? '').split('@')[0] ?? ''
  const parts = local.split(/[._-]+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
  }
  return local.slice(0, 2).toUpperCase() || '?'
}

export function Topbar({ onOpenNav }: TopbarProps) {
  const navigate = useNavigate()
  const { user, signOut } = useAuth()
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const currentYear = years.find((year) => year.is_current) ?? years[0]
  const yearLabel = yearsQuery.isLoading ? '...' : (currentYear?.name ?? 'Not set')
  const person = user?.person
  const displayName =
    user?.full_name ??
    [person?.first_name, person?.last_name].filter(Boolean).join(' ') ??
    ''
  const initials = initialsFromName(displayName) || initialsFromEmail(user?.email)
  const roles = user?.roles ?? []

  return (
    <header className="sticky top-0 z-30 flex min-h-16 shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#E2E8F0] bg-white px-4 py-2 md:px-7">
      {/* Left section */}
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <button
          type="button"
          onClick={onOpenNav}
          aria-label="Open navigation"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-[#334155] hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8] lg:hidden"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <GlobalSearch />

        <Breadcrumbs />
      </div>

      {/* Right section */}
      <div className="flex shrink-0 items-center gap-3 md:gap-5">
        <Link
          to="/app/academics"
          title="Open academic years"
          className="hidden items-center gap-1 rounded-md px-1 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8] lg:flex"
        >
          <span className="text-[13px] font-medium text-[#0C2340]">
            Academic Year: {yearLabel}
          </span>
        </Link>

        <NotificationMenu />

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              aria-label="Account menu"
              className="flex items-center gap-2 rounded-md px-1 py-1 hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8]"
            >
              <span
                aria-hidden="true"
                className="flex h-9 w-9 items-center justify-center rounded-full bg-[#1665D8] text-xs font-bold text-white"
              >
                {initials}
              </span>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-64">
            <DropdownMenuLabel className="space-y-0.5 font-normal">
              {displayName ? (
                <span className="block truncate text-sm font-semibold text-slate-900">
                  {displayName}
                </span>
              ) : null}
              <span className="block truncate text-xs text-slate-500">
                {user?.email ?? 'Signed in'}
              </span>
              {person?.phone ? (
                <span className="block truncate text-xs text-slate-500">
                  {person.phone}
                </span>
              ) : null}
              {roles.length > 0 ? (
                <span className="block truncate text-xs text-slate-400">
                  {roles.join(', ')}
                </span>
              ) : null}
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild className="cursor-pointer">
              <Link to="/app/profile" className="flex w-full items-center gap-2">
                <UserRound className="h-4 w-4" aria-hidden="true" />
                View profile
              </Link>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              className="cursor-pointer text-red-600 focus:text-red-600"
              onSelect={async () => {
                await signOut()
                navigate('/', { replace: true })
              }}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
}

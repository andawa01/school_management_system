import { useState } from 'react'
import { Menu, Search, ChevronDown, Bell } from 'lucide-react'

import { Breadcrumbs } from '@/components/layout/breadcrumbs'

export interface TopbarProps {
  onOpenNav?: () => void
}

export function Topbar({ onOpenNav }: TopbarProps) {
  const [academicYear] = useState('2027')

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

        <div className="relative hidden h-[38px] w-full max-w-[300px] items-center rounded-lg bg-[#F1F5F9] pl-3 pr-3 md:flex">
          <Search className="mr-2 h-4 w-4 shrink-0 text-[#64748B]" aria-hidden="true" />
          <input
            type="search"
            aria-label="Search"
            placeholder="Search anything..."
            className="w-full bg-transparent text-[13px] text-[#64748B] placeholder-[#64748B] outline-none"
          />
        </div>

        <Breadcrumbs />
      </div>

      {/* Right section */}
      <div className="flex shrink-0 items-center gap-3 md:gap-5">
        <button
          type="button"
          className="hidden items-center gap-1 rounded-md px-1 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8] lg:flex"
          aria-label={`Academic year ${academicYear}`}
        >
          <span className="text-[13px] font-medium text-[#0C2340]">
            Academic Year: {academicYear}
          </span>
          <ChevronDown className="h-4 w-4 text-[#0C2340]" aria-hidden="true" />
        </button>

        <button
          type="button"
          aria-label="Notifications, 3 unread"
          className="relative flex h-9 w-9 items-center justify-center rounded-md hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8]"
        >
          <Bell className="h-5 w-5 text-[#334155]" aria-hidden="true" />
          <span
            aria-hidden="true"
            className="absolute right-0 top-0 flex h-4 w-4 items-center justify-center rounded-full bg-[#EF4444] text-[10px] font-bold text-white"
          >
            3
          </span>
        </button>

        <button
          type="button"
          aria-label="Account menu"
          className="flex items-center gap-2 rounded-md px-1 py-1 hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8]"
        >
          <span
            aria-hidden="true"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-[#1665D8] font-bold text-white"
          >
            EA
          </span>
          <ChevronDown className="h-4 w-4 text-[#334155]" aria-hidden="true" />
        </button>
      </div>
    </header>
  )
}

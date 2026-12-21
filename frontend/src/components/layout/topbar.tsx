import { useState } from 'react'
import { Menu, Search, ChevronDown, Bell } from 'lucide-react'

import { Breadcrumbs } from '@/components/layout/breadcrumbs'

export interface TopbarProps {
  onOpenNav?: () => void
}

export function Topbar({ onOpenNav }: TopbarProps) {
  const [academicYear] = useState('2027')
  void onOpenNav

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between border-b border-[#E2E8F0] bg-white px-7">
      {/* Left section */}
      <div className="flex items-center gap-3">
        <button
          aria-label="Open navigation"
          className="flex h-8 w-8 items-center justify-center rounded-md text-[#334155] hover:bg-gray-100"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="relative w-[300px] h-[38px] rounded-lg bg-[#F1F5F9] flex items-center pl-3 pr-3">
          <Search className="h-4 w-4 text-[#64748B] mr-2" aria-hidden="true" />
          <input
            type="text"
            placeholder="Search anything..."
            className="w-full bg-transparent text-[13px] text-[#64748B] placeholder-[#64748B] outline-none"
          />
        </div>

        {/* Keep existing breadcrumbs untouched */}
        <Breadcrumbs />
      </div>

      {/* Right section */}
      <div className="flex items-center gap-5">
        {/* Academic Year selector */}
        <div className="flex items-center gap-1 cursor-pointer">
          <span className="text-[13px] font-medium text-[#0C2340]">
            Academic Year: {academicYear}
          </span>
          <ChevronDown className="h-4 w-4 text-[#0C2340]" aria-hidden="true" />
        </div>

        {/* Notification bell */}
        <div className="relative cursor-pointer">
          <Bell className="h-5 w-5 text-[#334155]" aria-hidden="true" />
          <span className="absolute -top-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#EF4444] text-[10px] font-bold text-white">
            3
          </span>
        </div>

        {/* User profile trigger */}
        <div className="flex items-center gap-2 cursor-pointer">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#1665D8] text-white font-bold">
            EA
          </div>
          <ChevronDown className="h-4 w-4 text-[#334155]" aria-hidden="true" />
        </div>
      </div>
    </header>
  )
}

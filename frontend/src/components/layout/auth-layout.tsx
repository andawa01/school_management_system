import { Suspense } from 'react'
import { School } from 'lucide-react'
import { Outlet } from 'react-router-dom'

import { RouteFallback } from '@/components/layout/route-fallback'

export function AuthLayout() {
  return (
    <div className="flex min-h-svh items-center justify-center bg-muted/30 p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex items-center justify-center gap-2 text-sm font-semibold">
          <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <School className="size-4" aria-hidden="true" />
          </span>
          School Management System
        </div>
        <Suspense fallback={<RouteFallback />}>
          <Outlet />
        </Suspense>
      </div>
    </div>
  )
}

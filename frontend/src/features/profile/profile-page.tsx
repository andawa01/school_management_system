import { useState, type ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  CalendarDays,
  CheckCircle2,
  Clock,
  Mail,
  MapPin,
  Pencil,
  Phone,
  ShieldCheck,
  UserRound,
  Users,
} from 'lucide-react'

import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useAuth } from '@/features/auth/use-auth'
import { formatDate, formatDateTime, formatEnumLabel } from '@/lib/format'

import { ProfileEditDialog } from './profile-edit-dialog'
import { cn } from '@/lib/utils'

function initialsFromName(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
  }
  return parts[0]?.slice(0, 2).toUpperCase() ?? '?'
}

function DetailTile({
  icon: Icon,
  label,
  value,
  className,
}: {
  icon: LucideIcon
  label: string
  value: string
  className?: string
}) {
  return (
    <div
      className={cn(
        'rounded-xl border border-slate-100 bg-slate-50/70 p-4 transition-colors hover:border-slate-200 hover:bg-slate-50',
        className,
      )}
    >
      <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
        <Icon className="h-3.5 w-3.5 shrink-0 text-brand-blue" aria-hidden="true" />
        {label}
      </div>
      <p className="mt-2 text-sm font-medium break-words text-slate-900">
        {value || 'Not set'}
      </p>
    </div>
  )
}

function InfoRow({
  icon: Icon,
  label,
  children,
}: {
  icon: LucideIcon
  label: string
  children: ReactNode
}) {
  return (
    <div className="flex items-start gap-3 border-b border-slate-100 py-3 last:border-b-0">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
        <Icon className="h-4 w-4" aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-xs font-medium text-slate-500">{label}</p>
        <div className="mt-0.5 text-sm font-medium break-words text-slate-900">
          {children}
        </div>
      </div>
    </div>
  )
}

export function ProfilePage() {
  const { user } = useAuth()
  const [editOpen, setEditOpen] = useState(false)

  if (!user) {
    return null
  }

  const person = user.person ?? null
  const displayName =
    user.full_name ??
    [person?.first_name, person?.middle_name, person?.last_name]
      .filter(Boolean)
      .join(' ')
  const initials = initialsFromName(displayName || user.email)
  const roleLabels = user.roles.map(formatEnumLabel)

  return (
    <div className="space-y-6">
      <PageHeader
        title="My profile"
        description="View and update your account and personal details."
        actions={
          <Button size="sm" onClick={() => setEditOpen(true)}>
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit profile
          </Button>
        }
      />

      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-brand-navy via-[#12335E] to-brand-blue p-6 text-white shadow-sm sm:p-8">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-16 h-64 w-64 rounded-full bg-brand-gold/20 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-28 right-24 h-64 w-64 rounded-full bg-white/10 blur-3xl"
        />
        <div className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-center gap-4">
            <span
              aria-hidden="true"
              className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl bg-brand-cream text-2xl font-bold text-brand-navy shadow-lg ring-4 ring-white/10"
            >
              {initials}
            </span>
            <div className="min-w-0">
              <h2 className="truncate text-2xl font-bold tracking-tight sm:text-3xl">
                {displayName || 'Your account'}
              </h2>
              <p className="mt-1 flex items-center gap-1.5 truncate text-sm text-white/75">
                <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {user.email}
              </p>
              {roleLabels.length > 0 ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {roleLabels.map((role) => (
                    <span
                      key={role}
                      className="rounded-full border border-white/15 bg-white/10 px-2.5 py-0.5 text-xs font-medium text-white"
                    >
                      {role}
                    </span>
                  ))}
                </div>
              ) : null}
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 self-start rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium text-white sm:self-center">
            <CheckCircle2
              className={cn(
                'h-3.5 w-3.5',
                user.is_active ? 'text-emerald-300' : 'text-slate-300',
              )}
              aria-hidden="true"
            />
            {user.is_active ? 'Active account' : 'Inactive account'}
          </span>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="rounded-2xl border-slate-200 shadow-sm lg:col-span-2">
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-blue/10 text-brand-blue">
              <UserRound className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="space-y-1">
              <CardTitle className="text-base">Personal details</CardTitle>
              <CardDescription>Details from your linked person record.</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {person ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <DetailTile
                  icon={UserRound}
                  label="First name"
                  value={person.first_name}
                />
                <DetailTile
                  icon={UserRound}
                  label="Middle name"
                  value={person.middle_name ?? 'Not set'}
                />
                <DetailTile
                  icon={UserRound}
                  label="Last name"
                  value={person.last_name}
                />
                <DetailTile
                  icon={CalendarDays}
                  label="Date of birth"
                  value={
                    person.date_of_birth ? formatDate(person.date_of_birth) : 'Not set'
                  }
                />
                <DetailTile
                  icon={UserRound}
                  label="Gender"
                  value={person.gender ?? 'Not set'}
                />
                <DetailTile
                  icon={Phone}
                  label="Phone"
                  value={person.phone ?? 'Not set'}
                />
                <DetailTile
                  icon={Mail}
                  label="Personal email"
                  value={person.email ?? 'Not set'}
                />
                <DetailTile
                  icon={MapPin}
                  label="Address"
                  value={person.address ?? 'Not set'}
                  className="sm:col-span-2"
                />
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-6 py-10 text-center">
                <span className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-blue/10 text-brand-blue">
                  <UserRound className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-4 text-sm font-semibold text-slate-900">
                  No personal record linked
                </p>
                <p className="mt-1 max-w-sm text-sm text-slate-500">
                  Use Edit profile to add your name, phone and other details. They will
                  be linked to your account.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="rounded-2xl border-slate-200 shadow-sm">
          <CardHeader className="flex-row items-center gap-3 space-y-0">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-navy/10 text-brand-navy">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="space-y-1">
              <CardTitle className="text-base">Account details</CardTitle>
              <CardDescription>Your sign-in account and access.</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="pt-0">
            <InfoRow icon={Mail} label="Login email">
              {user.email}
            </InfoRow>
            <InfoRow icon={CheckCircle2} label="Account status">
              <span
                className={cn(
                  'inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium',
                  user.is_active
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-slate-100 text-slate-600',
                )}
              >
                {user.is_active ? 'Active' : 'Inactive'}
              </span>
            </InfoRow>
            <InfoRow icon={Clock} label="Last login">
              {formatDateTime(user.last_login_at)}
            </InfoRow>
            <InfoRow icon={Users} label="Roles">
              {roleLabels.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {roleLabels.map((role) => (
                    <span
                      key={role}
                      className="rounded-full bg-brand-blue/10 px-2.5 py-0.5 text-xs font-medium text-brand-blue"
                    >
                      {role}
                    </span>
                  ))}
                </div>
              ) : (
                'No roles'
              )}
            </InfoRow>
          </CardContent>
        </Card>
      </div>

      {editOpen ? (
        <ProfileEditDialog
          key={person?.id ?? 'new'}
          person={person}
          open
          onOpenChange={setEditOpen}
        />
      ) : null}
    </div>
  )
}

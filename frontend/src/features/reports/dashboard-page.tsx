import { Link } from 'react-router-dom'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  LabelList,
} from 'recharts'
import {
  Calendar,
  CalendarCheck,
  ChevronDown,
  CreditCard,
  CheckCircle2,
  Megaphone,
  UserCheck,
  UserPlus,
  Users,
  Wallet,
} from 'lucide-react'

import { useAuth } from '@/features/auth/use-auth'

interface TooltipPayloadItem {
  name?: string
  value?: number | string
  color?: string
  dataKey?: string | number
}

interface ChartTooltipProps {
  active?: boolean
  label?: string | number
  payload?: TooltipPayloadItem[]
}

const overviewData = [
  { month: 'Jan', enrollment: 650, attendance: 500 },
  { month: 'Feb', enrollment: 750, attendance: 680 },
  { month: 'Mar', enrollment: 850, attendance: 820 },
  { month: 'Apr', enrollment: 1000, attendance: 950 },
  { month: 'May', enrollment: 1150, attendance: 1080 },
  { month: 'Jun', enrollment: 1300, attendance: 1150 },
]

const feeData = [
  { month: 'Jan', amount: 12 },
  { month: 'Feb', amount: 14.5 },
  { month: 'Mar', amount: 15.8 },
  { month: 'Apr', amount: 17 },
  { month: 'May', amount: 16.4 },
  { month: 'Jun', amount: 18.5 },
]

const recentActivity = [
  {
    icon: UserPlus,
    tone: 'bg-brand-blue/10 text-brand-blue',
    text: 'New student admission – Mary Wanjiku',
    time: '2h ago',
  },
  {
    icon: CreditCard,
    tone: 'bg-brand-navy/10 text-brand-navy',
    text: 'Fee payment received – KES 25,000',
    time: '3h ago',
  },
  {
    icon: CheckCircle2,
    tone: 'bg-brand-gold/15 text-[#8a6d1f]',
    text: 'Attendance updated – Form 1A',
    time: '4h ago',
  },
  {
    icon: Megaphone,
    tone: 'bg-brand-cream text-brand-navy',
    text: 'New exam result published',
    time: '5h ago',
  },
]

const upcomingEvents = [
  { day: '24', month: 'Dec', title: 'End of Term Exams', place: 'Main Hall · 9:00 AM' },
  { day: '05', month: 'Jan', title: 'Term 2 Begins', place: 'Whole School' },
  {
    day: '12',
    month: 'Jan',
    title: 'Parents-Teachers Meeting',
    place: 'Auditorium · 10:00 AM',
  },
  { day: '18', month: 'Jan', title: 'Inter-House Sports Day', place: 'School Field' },
]

function OverviewTooltip({ active, payload, label }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) {
    return null
  }
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-slate-700">{label}</p>
      {payload.map((item) => (
        <p
          key={String(item.dataKey)}
          className="flex items-center gap-2 text-slate-600"
        >
          <span
            className="inline-block h-2 w-2 rounded-full"
            style={{ backgroundColor: item.color }}
          />
          <span className="capitalize">{item.name ?? item.dataKey}:</span>
          <span className="font-medium text-slate-900">
            {Number(item.value).toLocaleString()}
          </span>
        </p>
      ))}
    </div>
  )
}

function FeeTooltip({ active, payload, label }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) {
    return null
  }
  return (
    <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-slate-700">{label}</p>
      <p className="text-slate-600">
        Collected:{' '}
        <span className="font-medium text-slate-900">{payload[0].value}M</span>
      </p>
    </div>
  )
}

function FeeBarLabel(props: {
  x?: number | string
  y?: number | string
  width?: number | string
  value?: number | string
  index?: number
}) {
  const { x = 0, y = 0, width = 0, value, index } = props
  if (value !== 18.5 || typeof x !== 'number' || typeof y !== 'number') {
    return null
  }
  const cx = x + Number(width) / 2
  return (
    <g>
      <rect
        x={cx - 27}
        y={y - 34}
        width={54}
        height={22}
        rx={11}
        fill="#0C2340"
        opacity={index === undefined ? 1 : 0.96}
      />
      <text
        x={cx}
        y={y - 19}
        textAnchor="middle"
        fill="#FFFFFF"
        fontSize={11}
        fontWeight={700}
      >
        {value}M
      </text>
    </g>
  )
}

export function DashboardPage() {
  const { user } = useAuth()
  const namePart = user?.email?.split('@')[0]?.split(/[._-]/)[0] ?? ''
  const firstName =
    user?.person?.first_name ||
    user?.full_name?.trim().split(/\s+/)[0] ||
    (namePart ? namePart[0].toUpperCase() + namePart.slice(1) : '')
  const today = new Date().toLocaleDateString('en-GB', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })

  return (
    <div className="space-y-5 rounded-2xl bg-[#F8FAFC] p-4 font-sans sm:p-5 lg:p-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            {firstName ? `Good morning, ${firstName}!` : 'Good morning!'}
          </h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Here&apos;s what&apos;s happening at Pinecrest Academy today.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm">
            <Calendar className="h-4 w-4 text-slate-400" aria-hidden="true" />
            {today}
          </div>
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm transition-colors hover:bg-slate-50"
          >
            Academic Year: 2026/2027
            <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative overflow-hidden rounded-2xl border border-slate-200/60 bg-brand-blue/5 p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-blue text-white shadow-sm">
              <Users className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="text-xs font-medium text-emerald-600">↑ 5%</span>
          </div>
          <p className="mt-4 text-2xl font-bold tracking-tight text-slate-900">1,248</p>
          <p className="mt-0.5 text-sm text-slate-500">Total Students</p>
        </div>

        <div className="relative overflow-hidden rounded-2xl border border-slate-200/60 bg-brand-cream p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-navy text-brand-cream shadow-sm">
              <UserCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="text-xs font-medium text-emerald-600">↑ 2%</span>
          </div>
          <p className="mt-4 text-2xl font-bold tracking-tight text-slate-900">98</p>
          <p className="mt-0.5 text-sm text-slate-500">Staff Members</p>
        </div>

        <div className="relative overflow-hidden rounded-2xl border border-slate-200/60 bg-brand-navy/5 p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-navy text-white shadow-sm">
              <CalendarCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="text-xs font-medium text-emerald-600">↑ 0.4%</span>
          </div>
          <p className="mt-4 text-2xl font-bold tracking-tight text-slate-900">96.5%</p>
          <p className="mt-0.5 text-sm text-slate-500">Attendance Today</p>
        </div>

        <div className="relative overflow-hidden rounded-2xl border border-slate-200/60 bg-brand-gold/10 p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-gold text-brand-navy shadow-sm">
              <Wallet className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="text-xs font-medium text-emerald-600">↑ 6%</span>
          </div>
          <p className="mt-4 text-2xl font-bold tracking-tight text-slate-900">
            KES 18.5M
          </p>
          <p className="mt-0.5 text-sm text-slate-500">Fee Collection (YTD)</p>
        </div>
      </div>

      {/* Analytics row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Academic overview */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7">
          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Academic Overview
            </h2>
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-4 text-xs text-slate-500">
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-brand-blue" />
                  Enrollment
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  Attendance
                </span>
              </div>
              <button
                type="button"
                className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                This Year
                <ChevronDown
                  className="h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
              </button>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={overviewData}
                margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="enrollmentFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#1665D8" stopOpacity={0.18} />
                    <stop offset="100%" stopColor="#1665D8" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="attendanceFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#10B981" stopOpacity={0.18} />
                    <stop offset="100%" stopColor="#10B981" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  strokeDasharray="4 4"
                  stroke="#F1F5F9"
                  vertical={false}
                />
                <XAxis
                  dataKey="month"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: '#94A3B8', fontSize: 12 }}
                  dy={8}
                />
                <YAxis
                  domain={[0, 1500]}
                  ticks={[0, 500, 1000, 1500]}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: '#94A3B8', fontSize: 12 }}
                  tickFormatter={(value: number) => value.toLocaleString()}
                />
                <Tooltip content={<OverviewTooltip />} cursor={{ stroke: '#E2E8F0' }} />
                <Area
                  type="monotone"
                  dataKey="enrollment"
                  name="Enrollment"
                  stroke="#1665D8"
                  strokeWidth={2.5}
                  fill="url(#enrollmentFill)"
                  activeDot={{ r: 4, strokeWidth: 2, stroke: '#fff' }}
                />
                <Area
                  type="monotone"
                  dataKey="attendance"
                  name="Attendance"
                  stroke="#10B981"
                  strokeWidth={2.5}
                  fill="url(#attendanceFill)"
                  activeDot={{ r: 4, strokeWidth: 2, stroke: '#fff' }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Right column */}
        <div className="flex flex-col gap-5 lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">Fee Collection</h2>
              <button
                type="button"
                className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100"
              >
                This Term
                <ChevronDown
                  className="h-3.5 w-3.5 text-slate-400"
                  aria-hidden="true"
                />
              </button>
            </div>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={feeData}
                  margin={{ top: 36, right: 4, left: -18, bottom: 0 }}
                  barCategoryGap="28%"
                >
                  <CartesianGrid
                    strokeDasharray="4 4"
                    stroke="#F1F5F9"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="month"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#94A3B8', fontSize: 12 }}
                    dy={8}
                  />
                  <YAxis
                    domain={[0, 20]}
                    ticks={[0, 5, 10, 15, 20]}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#94A3B8', fontSize: 12 }}
                    tickFormatter={(value: number) => `${value}M`}
                  />
                  <Tooltip content={<FeeTooltip />} cursor={{ fill: '#F8FAFC' }} />
                  <Bar
                    dataKey="amount"
                    fill="#D4AF37"
                    radius={[6, 6, 0, 0]}
                    name="Amount"
                  >
                    <LabelList dataKey="amount" content={<FeeBarLabel />} />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Promo card */}
          <div className="relative flex min-h-[160px] items-center overflow-hidden rounded-2xl bg-slate-900 p-6 text-white">
            <img
              src="/dashboard-students.jpg"
              alt=""
              className="absolute inset-0 h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-slate-950/95 via-slate-900/80 to-transparent" />
            <svg
              className="pointer-events-none absolute bottom-0 left-0 h-16 w-full"
              viewBox="0 0 400 80"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path
                d="M0,64 C90,90 150,30 230,44 C300,56 350,30 400,18 L400,80 L0,80 Z"
                fill="#D4AF37"
                opacity="0.92"
              />
            </svg>
            <div className="relative z-10 max-w-[75%]">
              <p className="text-xl font-bold leading-snug">
                Building a Brighter Future Together
              </p>
              <p className="mt-1 text-xs text-slate-300">
                Smart School Management for a Better Tomorrow
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Recent activity */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Activity</h2>
            <Link
              to="/app/communications"
              className="text-xs font-medium text-brand-blue hover:underline"
            >
              View all →
            </Link>
          </div>
          <ul className="divide-y divide-slate-100">
            {recentActivity.map((item) => {
              const Icon = item.icon
              return (
                <li
                  key={item.text}
                  className="-mx-2 flex items-center gap-3 rounded-xl px-2 py-3 transition-colors hover:bg-slate-50/80"
                >
                  <span
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${item.tone}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-800">
                    {item.text}
                  </span>
                  <span className="shrink-0 text-xs text-slate-400">{item.time}</span>
                </li>
              )
            })}
          </ul>
        </div>

        {/* Upcoming events */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Upcoming Events</h2>
            <Link
              to="/app/communications"
              className="text-xs font-medium text-brand-blue hover:underline"
            >
              View all →
            </Link>
          </div>
          <ul className="divide-y divide-slate-100">
            {upcomingEvents.map((event) => (
              <li
                key={`${event.day}-${event.month}`}
                className="-mx-2 flex items-center gap-3 rounded-xl px-2 py-2.5 transition-colors hover:bg-slate-50/80"
              >
                <span className="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-brand-blue/10 text-brand-blue">
                  <span className="text-sm font-bold leading-none">{event.day}</span>
                  <span className="mt-0.5 text-[10px] font-medium uppercase leading-none">
                    {event.month}
                  </span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-slate-800">
                    {event.title}
                  </span>
                  <span className="block truncate text-xs text-slate-400">
                    {event.place}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}

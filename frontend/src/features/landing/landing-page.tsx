import { useState } from 'react'
import {
  ArrowRight,
  Award,
  BarChart3,
  BookOpen,
  CalendarCheck,
  CalendarDays,
  Check,
  ChevronDown,
  ClipboardList,
  FileText,
  GraduationCap,
  Lock,
  LogIn,
  Mail,
  MapPin,
  Megaphone,
  Menu,
  Phone,
  ShieldCheck,
  Sparkles,
  Star,
  Wallet,
  X,
  type LucideIcon,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { AcademyCrest } from '@/features/auth/academy-crest'

const NAV_LINKS = [
  { label: 'About', href: '#about' },
  { label: 'Features', href: '#features' },
  { label: 'For Staff', href: '#roles' },
  { label: 'FAQ', href: '#faq' },
]

const STATS = [
  { value: '5', label: 'Staff roles', note: 'Tailored access for every role' },
  {
    value: '10+',
    label: 'Connected modules',
    note: 'From admissions to finance and reports',
  },
  {
    value: '2FA',
    label: 'Protected sign-in',
    note: 'Mandatory MFA for administrators',
  },
  {
    value: '100%',
    label: 'Server-side security',
    note: 'Permissions checked on every request',
  },
]

const FEATURES: { icon: LucideIcon; title: string; description: string }[] = [
  {
    icon: BookOpen,
    title: 'Academic setup',
    description:
      'Manage academic years, terms, grade levels, class sections, subjects and rooms in one place.',
  },
  {
    icon: GraduationCap,
    title: 'Student records & admissions',
    description:
      'Keep admissions, guardian links, class placement and full student profiles in a secure record.',
  },
  {
    icon: CalendarCheck,
    title: 'Attendance tracking',
    description:
      'Mark full-day attendance quickly and handle corrections through a clear review workflow.',
  },
  {
    icon: FileText,
    title: 'Assessments & results',
    description:
      'Create assessments, enter marks, review submissions, approve results and publish report cards.',
  },
  {
    icon: CalendarDays,
    title: 'Timetables',
    description:
      'Plan class, teacher and room schedules with automatic conflict checks before you save.',
  },
  {
    icon: Wallet,
    title: 'Finance & fees',
    description:
      'Set fee structures, raise invoices, record payments, issue receipts and review refunds.',
  },
  {
    icon: Megaphone,
    title: 'School communications',
    description:
      'Share announcements and academic calendar events with the staff who need to know.',
  },
  {
    icon: BarChart3,
    title: 'Reports & dashboards',
    description:
      'Give each role a clear dashboard and reports that turn school data into better decisions.',
  },
]

const ABOUT_POINTS = [
  'Clear workflows from admission to graduation.',
  'Each role sees only the tools and records it needs.',
  'Server-side permissions, encrypted passwords and MFA for administrators.',
  'Audit logging keeps a record of important actions.',
]

const ROLES: { icon: LucideIcon; title: string; description: string }[] = [
  {
    icon: ShieldCheck,
    title: 'School administrator',
    description:
      'Oversees the whole school: people, settings, finance and school-wide reports.',
  },
  {
    icon: Award,
    title: 'Head teacher',
    description: 'Leads academic oversight, reviews attendance and approves results.',
  },
  {
    icon: BookOpen,
    title: 'Teacher',
    description:
      'Manages assigned classes, marks attendance and enters assessment results.',
  },
  {
    icon: Wallet,
    title: 'Accountant',
    description: 'Handles fees, invoices, payments, refunds and financial reporting.',
  },
  {
    icon: ClipboardList,
    title: 'Receptionist',
    description: 'Runs admissions and maintains student and guardian records.',
  },
]

const STEPS = [
  {
    title: 'Sign in securely',
    description:
      'Use your staff email and password. School administrators set up two-step verification on first sign-in.',
  },
  {
    title: 'Work in your role',
    description:
      'Mark attendance, enter results, record payments or manage admissions. Each role gets its own tools.',
  },
  {
    title: 'See the full picture',
    description:
      'Dashboards and reports give leadership a clear view of the school at any time.',
  },
]

const TESTIMONIALS = [
  {
    quote:
      'Attendance used to take half a lesson. Now the whole class is marked before the register closes.',
    name: 'Grace M.',
    role: 'Head Teacher',
    initials: 'GM',
  },
  {
    quote:
      'I can see every payment and outstanding balance for the term in one place. Reconciliation is much faster.',
    name: 'Daniel O.',
    role: 'Accountant',
    initials: 'DO',
  },
  {
    quote:
      'Admissions and guardian records are finally neat and easy to find. Placement takes minutes.',
    name: 'Amina K.',
    role: 'Receptionist',
    initials: 'AK',
  },
]

const FAQS = [
  {
    question: 'Who can use the portal?',
    answer:
      'Staff accounts are available for school administrators, head teachers, teachers, accountants and receptionists. Students and guardians do not have login accounts in Version 1.',
  },
  {
    question: 'How do staff get an account?',
    answer:
      'A school administrator creates every account. There is no public sign-up on this website.',
  },
  {
    question: 'Is two-step verification supported?',
    answer:
      'Yes. Every school administrator must enable two-step verification. Other staff can also enable it for their account.',
  },
  {
    question: 'What happens on my first sign-in as an administrator?',
    answer:
      'You set up an authenticator app with a setup key, confirm one code and save your recovery codes before you enter the portal.',
  },
  {
    question: 'Can I reset my password?',
    answer:
      'Yes. Choose "Forgot password?" on the sign-in page. Enter your email address and follow the reset link. A reset ends every active session for your account.',
  },
  {
    question: 'Is school data secure?',
    answer:
      'Sessions use secure HTTP-only cookies, permissions are enforced by the server for every request and important sign-in actions are recorded in an audit log.',
  },
]

function SectionHeading({
  eyebrow,
  title,
  description,
  align = 'center',
}: {
  eyebrow: string
  title: string
  description?: string
  align?: 'center' | 'left'
}) {
  return (
    <div
      className={
        align === 'center' ? 'mx-auto max-w-2xl text-center' : 'max-w-2xl text-left'
      }
    >
      <p className="text-xs font-semibold tracking-[0.18em] text-[#1665D8] uppercase">
        {eyebrow}
      </p>
      <h2 className="mt-3 text-3xl font-bold tracking-tight text-[#0C2340] sm:text-4xl">
        {title}
      </h2>
      {description ? (
        <p className="mt-4 text-base leading-relaxed text-slate-600">{description}</p>
      ) : null}
    </div>
  )
}

export function LandingPage() {
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="min-h-svh bg-white font-sans text-slate-900">
      <header className="sticky top-0 z-50 border-b border-slate-200/70 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link
            to="/"
            onClick={() => setMenuOpen(false)}
            className="flex shrink-0 items-center gap-2.5 focus-visible:rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1665D8]"
          >
            <AcademyCrest className="size-9" />
            <span className="leading-tight">
              <span className="block text-sm font-bold tracking-tight text-[#0C2340] sm:text-base">
                Pinecrest Academy
              </span>
              <span className="hidden text-[11px] text-slate-500 sm:block">
                School Management Portal
              </span>
            </span>
          </Link>

          <nav className="hidden items-center gap-7 md:flex" aria-label="Main">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-sm font-medium text-slate-600 transition-colors hover:text-[#0C2340] focus-visible:rounded focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1665D8]"
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <Link
              to="/auth/login"
              className="hidden h-10 items-center gap-2 rounded-lg bg-[#1665D8] px-4 text-sm font-semibold text-white transition-colors hover:bg-[#1254B8] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-none sm:inline-flex"
            >
              <LogIn className="size-4" aria-hidden="true" />
              Sign In
            </Link>
            <button
              type="button"
              onClick={() => setMenuOpen((open) => !open)}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              className="flex size-10 items-center justify-center rounded-lg border border-slate-200 text-[#0C2340] transition-colors hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none md:hidden"
            >
              {menuOpen ? (
                <X className="size-5" aria-hidden="true" />
              ) : (
                <Menu className="size-5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {menuOpen ? (
          <nav
            id="mobile-menu"
            aria-label="Mobile"
            className="border-t border-slate-200/70 bg-white px-4 py-4 md:hidden"
          >
            <ul className="space-y-1">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <a
                    href={link.href}
                    onClick={() => setMenuOpen(false)}
                    className="block rounded-lg px-3 py-2.5 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50"
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
            <Link
              to="/auth/login"
              onClick={() => setMenuOpen(false)}
              className="mt-3 flex h-11 items-center justify-center gap-2 rounded-lg bg-[#1665D8] text-sm font-semibold text-white transition-colors hover:bg-[#1254B8]"
            >
              <LogIn className="size-4" aria-hidden="true" />
              Sign In to Portal
            </Link>
          </nav>
        ) : null}
      </header>

      <main>
        <section className="relative overflow-hidden bg-[#F3F6FA]">
          <div className="pointer-events-none absolute inset-0" aria-hidden="true">
            <div className="absolute -top-24 -left-24 size-[420px] rounded-full bg-[#1665D8]/10 blur-3xl" />
            <div className="absolute top-1/3 -right-24 size-[380px] rounded-full bg-[#EAB308]/10 blur-3xl" />
          </div>

          <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-4 py-16 sm:px-6 sm:py-20 lg:grid-cols-[1.05fr_0.95fr] lg:gap-12 lg:px-8 lg:py-24">
            <div>
              <span className="inline-flex items-center gap-2 rounded-full border border-[#CBD5E1] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#0C2340] shadow-sm">
                <Sparkles className="size-3.5 text-[#EAB308]" aria-hidden="true" />
                School Management System
              </span>
              <h1 className="mt-6 text-4xl leading-[1.08] font-bold tracking-tight text-[#0C2340] sm:text-5xl lg:text-[56px]">
                Run your entire school from{' '}
                <span className="text-[#1665D8]">one place.</span>
              </h1>
              <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
                Pinecrest Academy&apos;s portal brings admissions, attendance,
                assessments, fees and school reports together for every staff role.
              </p>

              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link
                  to="/auth/login"
                  className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-[#1665D8] px-6 text-sm font-semibold text-white transition-colors hover:bg-[#1254B8] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-none"
                >
                  <LogIn className="size-4" aria-hidden="true" />
                  Sign In to Portal
                </Link>
                <a
                  href="#features"
                  className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-[#CBD5E1] bg-white px-6 text-sm font-semibold text-[#0C2340] transition-colors hover:border-[#1665D8]/40 hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
                >
                  Explore Features
                  <ArrowRight className="size-4" aria-hidden="true" />
                </a>
              </div>

              <ul className="mt-8 flex flex-wrap gap-x-6 gap-y-2.5 text-sm text-slate-600">
                {[
                  'Role-based access',
                  'Two-step verification',
                  'Secure audit trail',
                ].map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <Check
                      className="size-4 shrink-0 text-[#1665D8]"
                      aria-hidden="true"
                    />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            <div className="relative mx-auto w-full max-w-[480px]">
              <div
                className="absolute -top-8 -right-6 hidden size-40 rounded-full bg-[#EAB308]/20 blur-2xl sm:block"
                aria-hidden="true"
              />
              <div
                className="absolute -bottom-10 -left-8 hidden size-52 rounded-full bg-[#1665D8]/15 blur-2xl sm:block"
                aria-hidden="true"
              />

              <div className="relative overflow-hidden rounded-[28px] border-[6px] border-white shadow-[0_30px_80px_-30px_rgba(12,35,64,0.45)]">
                <img
                  src="/login-campus.jpg"
                  alt="Pinecrest Academy campus"
                  className="aspect-[4/5] w-full object-cover"
                />
                <div
                  className="absolute inset-0 bg-gradient-to-t from-[#0C2340]/40 via-transparent to-transparent"
                  aria-hidden="true"
                />
                <div className="absolute bottom-5 left-5 rounded-xl bg-[#0C2340]/80 px-4 py-3 text-white backdrop-blur-sm">
                  <p className="text-xs text-white/70">Pinecrest Academy</p>
                  <p className="text-sm font-semibold">School Management Portal</p>
                </div>
              </div>

              <div className="absolute top-8 -left-3 w-[190px] rounded-2xl border border-slate-100 bg-white p-4 shadow-xl sm:-left-10">
                <div className="flex items-center gap-3">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                    <CalendarCheck className="size-5" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">
                      Attendance today
                    </p>
                    <p className="text-xl font-bold text-[#0C2340]">96.4%</p>
                  </div>
                </div>
              </div>

              <div className="absolute -right-3 bottom-16 w-[200px] rounded-2xl border border-slate-100 bg-white p-4 shadow-xl sm:-right-10">
                <div className="flex items-center justify-between">
                  <p className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">
                    Fee collection
                  </p>
                  <span className="text-sm font-bold text-[#0C2340]">82%</span>
                </div>
                <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full w-[82%] rounded-full bg-[#1665D8]" />
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  Term 2 · 218 invoices paid
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="bg-[#0C2340] text-white">
          <div className="mx-auto grid max-w-7xl grid-cols-2 gap-8 px-4 py-12 sm:px-6 lg:grid-cols-4 lg:px-8">
            {STATS.map((stat) => (
              <div key={stat.label}>
                <p className="text-3xl font-bold text-[#EAB308] sm:text-4xl">
                  {stat.value}
                </p>
                <p className="mt-1.5 text-sm font-semibold text-white">{stat.label}</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-300 sm:text-sm">
                  {stat.note}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section id="features" className="scroll-mt-20 bg-white py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading
              eyebrow="Everything in one portal"
              title="Everything your school needs, connected."
              description="From the first admission to the final report card, every workflow lives in one secure system."
            />

            <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {FEATURES.map((feature) => (
                <article
                  key={feature.title}
                  className="group rounded-2xl border border-slate-200 bg-white p-6 transition-all duration-200 hover:-translate-y-1 hover:border-[#1665D8]/30 hover:shadow-[0_18px_40px_-22px_rgba(12,35,64,0.35)]"
                >
                  <span className="flex size-11 items-center justify-center rounded-xl bg-[#F3F6FA] text-[#1665D8] transition-colors group-hover:bg-[#1665D8] group-hover:text-white">
                    <feature.icon className="size-5" aria-hidden="true" />
                  </span>
                  <h3 className="mt-4 text-base font-semibold text-[#0C2340]">
                    {feature.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">
                    {feature.description}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="about" className="scroll-mt-20 bg-[#F3F6FA] py-20 sm:py-24">
          <div className="mx-auto grid max-w-7xl items-center gap-14 px-4 sm:px-6 lg:grid-cols-2 lg:gap-16 lg:px-8">
            <div className="relative">
              <div
                className="absolute -top-5 -left-5 hidden h-28 w-28 rounded-2xl border-4 border-[#EAB308]/70 lg:block"
                aria-hidden="true"
              />
              <div className="relative overflow-hidden rounded-[28px] border-[6px] border-white shadow-xl">
                <img
                  src="/landing-classroom.jpg"
                  alt="Students learning with their teacher in a bright classroom"
                  className="aspect-[4/3] w-full object-cover"
                />
              </div>
              <div className="absolute -bottom-6 left-6 right-6 rounded-2xl bg-[#0C2340] px-5 py-4 text-white shadow-xl sm:left-10 sm:right-auto sm:max-w-xs">
                <div className="flex items-center gap-3">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-[#EAB308]/20 text-[#EAB308]">
                    <ShieldCheck className="size-5" aria-hidden="true" />
                  </span>
                  <p className="text-sm leading-snug font-medium">
                    Secure by design for every member of staff.
                  </p>
                </div>
              </div>
            </div>

            <div className="pt-6 lg:pt-0">
              <SectionHeading
                align="left"
                eyebrow="About the portal"
                title="Built for the way your school works."
                description="Pinecrest Academy's management portal gives every staff member one clear workspace. Records stay accurate, approvals follow the right order and leadership always has the latest numbers."
              />

              <ul className="mt-8 space-y-4">
                {ABOUT_POINTS.map((point) => (
                  <li key={point} className="flex items-start gap-3">
                    <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-[#1665D8] text-white">
                      <Check className="size-3" aria-hidden="true" />
                    </span>
                    <span className="text-sm leading-relaxed text-slate-700">
                      {point}
                    </span>
                  </li>
                ))}
              </ul>

              <div className="mt-9 flex flex-wrap gap-3">
                <Link
                  to="/auth/login"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#1665D8] px-5 text-sm font-semibold text-white transition-colors hover:bg-[#1254B8] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-none"
                >
                  Open the portal
                  <ArrowRight className="size-4" aria-hidden="true" />
                </Link>
                <a
                  href="#roles"
                  className="inline-flex h-11 items-center justify-center rounded-xl border border-[#CBD5E1] bg-white px-5 text-sm font-semibold text-[#0C2340] transition-colors hover:border-[#1665D8]/40 hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
                >
                  See staff roles
                </a>
              </div>
            </div>
          </div>
        </section>

        <section id="roles" className="scroll-mt-20 bg-white py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading
              eyebrow="For every staff role"
              title="One portal, five tailored views."
              description="Every member of staff signs in with their own account and sees only what their role allows."
            />

            <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {ROLES.map((role) => (
                <article
                  key={role.title}
                  className="flex gap-4 rounded-2xl border border-slate-200 bg-[#F8FAFC] p-6"
                >
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-[#0C2340] text-[#EAB308]">
                    <role.icon className="size-5" aria-hidden="true" />
                  </span>
                  <div>
                    <h3 className="text-base font-semibold text-[#0C2340]">
                      {role.title}
                    </h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
                      {role.description}
                    </p>
                  </div>
                </article>
              ))}

              <article className="flex flex-col justify-center gap-2 rounded-2xl border border-dashed border-[#1665D8]/30 bg-[#1665D8]/5 p-6">
                <span className="flex items-center gap-2 text-sm font-semibold text-[#0C2340]">
                  <Lock className="size-4 text-[#1665D8]" aria-hidden="true" />
                  Permissions enforced by the backend
                </span>
                <p className="text-sm leading-relaxed text-slate-600">
                  Route guards are for display only. The server checks every request
                  against the signed-in user&apos;s permissions.
                </p>
              </article>
            </div>
          </div>
        </section>

        <section className="bg-[#F3F6FA] py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading
              eyebrow="How it works"
              title="From sign-in to school-wide insight."
              description="Three simple steps keep the whole school moving."
            />

            <div className="mt-14 grid gap-6 md:grid-cols-3">
              {STEPS.map((step, index) => (
                <article
                  key={step.title}
                  className="rounded-2xl border border-slate-200/80 bg-white p-7 shadow-sm"
                >
                  <span className="text-xs font-bold tracking-[0.2em] text-[#1665D8] uppercase">
                    Step {index + 1}
                  </span>
                  <h3 className="mt-3 text-lg font-semibold text-[#0C2340]">
                    {step.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">
                    {step.description}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="bg-white py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <SectionHeading
              eyebrow="Staff voices"
              title="Loved by the people who run the school."
              description="A day in the portal is simpler for every member of staff."
            />

            <div className="mt-14 grid gap-6 md:grid-cols-3">
              {TESTIMONIALS.map((item) => (
                <figure
                  key={item.name}
                  className="flex flex-col rounded-2xl border border-slate-200 bg-[#F8FAFC] p-7"
                >
                  <div
                    className="flex gap-1 text-[#EAB308]"
                    aria-label="5 out of 5 stars"
                  >
                    {Array.from({ length: 5 }).map((_, index) => (
                      <Star
                        key={index}
                        className="size-4 fill-current"
                        aria-hidden="true"
                      />
                    ))}
                  </div>
                  <blockquote className="mt-4 flex-1 text-sm leading-relaxed text-slate-700">
                    &ldquo;{item.quote}&rdquo;
                  </blockquote>
                  <figcaption className="mt-6 flex items-center gap-3">
                    <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#0C2340] text-xs font-bold text-[#EAB308]">
                      {item.initials}
                    </span>
                    <span>
                      <span className="block text-sm font-semibold text-[#0C2340]">
                        {item.name}
                      </span>
                      <span className="block text-xs text-slate-500">{item.role}</span>
                    </span>
                  </figcaption>
                </figure>
              ))}
            </div>
          </div>
        </section>

        <section id="faq" className="scroll-mt-20 bg-[#F3F6FA] py-20 sm:py-24">
          <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
            <SectionHeading
              eyebrow="Questions"
              title="Frequently asked questions"
              description="Everything you need to know before signing in."
            />

            <div className="mt-12 space-y-3">
              {FAQS.map((faq) => (
                <details
                  key={faq.question}
                  className="group rounded-xl border border-slate-200 bg-white px-5 open:border-[#1665D8]/30 open:shadow-sm"
                >
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-4 text-left text-sm font-semibold text-[#0C2340] [&::-webkit-details-marker]:hidden">
                    {faq.question}
                    <ChevronDown
                      className="size-4 shrink-0 text-slate-500 transition-transform group-open:rotate-180"
                      aria-hidden="true"
                    />
                  </summary>
                  <p className="pb-4 text-sm leading-relaxed text-slate-600">
                    {faq.answer}
                  </p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="bg-white pb-20 sm:pb-24">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="relative overflow-hidden rounded-[32px] bg-[#0C2340] px-6 py-14 text-center sm:px-12 sm:py-16">
              <div
                className="pointer-events-none absolute -top-20 -left-16 size-64 rounded-full bg-[#1665D8]/25 blur-3xl"
                aria-hidden="true"
              />
              <div
                className="pointer-events-none absolute -right-16 -bottom-24 size-72 rounded-full bg-[#EAB308]/15 blur-3xl"
                aria-hidden="true"
              />

              <div className="relative">
                <span className="mx-auto flex size-16 items-center justify-center rounded-2xl bg-white p-2 shadow-lg">
                  <AcademyCrest className="size-12" />
                </span>
                <h2 className="mt-6 text-3xl font-bold tracking-tight text-white sm:text-4xl">
                  Welcome back to your school portal.
                </h2>
                <p className="mx-auto mt-4 max-w-xl text-base leading-relaxed text-slate-300">
                  Sign in with your staff account to pick up where you left off.
                </p>
                <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
                  <Link
                    to="/auth/login"
                    className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-[#1665D8] px-7 text-sm font-semibold text-white transition-colors hover:bg-[#1254B8] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0C2340] focus-visible:outline-none"
                  >
                    <LogIn className="size-4" aria-hidden="true" />
                    Sign In to Portal
                  </Link>
                  <a
                    href="#faq"
                    className="inline-flex h-12 items-center justify-center rounded-xl border border-white/25 px-7 text-sm font-semibold text-white transition-colors hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0C2340] focus-visible:outline-none"
                  >
                    Read the FAQ
                  </a>
                </div>
                <p className="mt-5 text-xs text-slate-400">
                  Forgot your password?{' '}
                  <Link
                    to="/auth/forgot-password"
                    className="font-medium text-[#EAB308] hover:underline"
                  >
                    Reset it here
                  </Link>
                  .
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="bg-[#081A30] text-slate-300">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-2 lg:grid-cols-4 lg:px-8">
          <div>
            <Link
              to="/"
              className="flex items-center gap-3 text-white focus-visible:rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1665D8]"
            >
              <span className="flex size-11 items-center justify-center rounded-xl bg-white p-1.5">
                <AcademyCrest className="size-8" />
              </span>
              <span>
                <span className="block text-base font-bold">Pinecrest Academy</span>
                <span className="block text-xs text-slate-400">
                  School Management System
                </span>
              </span>
            </Link>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-slate-400">
              Knowledge Today, A Brighter Tomorrow. One secure portal for the people who
              keep the school running.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-white">Explore</h3>
            <ul className="mt-4 space-y-2.5 text-sm">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <a
                    href={link.href}
                    className="text-slate-400 transition-colors hover:text-white"
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-white">Portal</h3>
            <ul className="mt-4 space-y-2.5 text-sm">
              <li>
                <Link
                  to="/auth/login"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Staff sign in
                </Link>
              </li>
              <li>
                <Link
                  to="/auth/forgot-password"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Forgot password
                </Link>
              </li>
              <li>
                <a
                  href="#roles"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Staff roles
                </a>
              </li>
              <li>
                <a
                  href="#faq"
                  className="text-slate-400 transition-colors hover:text-white"
                >
                  Help &amp; FAQ
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-semibold text-white">Contact</h3>
            <ul className="mt-4 space-y-3 text-sm text-slate-400">
              <li className="flex items-start gap-2.5">
                <MapPin
                  className="mt-0.5 size-4 shrink-0 text-[#EAB308]"
                  aria-hidden="true"
                />
                Pinecrest Academy, Nairobi, Kenya
              </li>
              <li className="flex items-center gap-2.5">
                <Mail className="size-4 shrink-0 text-[#EAB308]" aria-hidden="true" />
                <a href="mailto:info@pinecrest.ac.ke" className="hover:text-white">
                  info@pinecrest.ac.ke
                </a>
              </li>
              <li className="flex items-center gap-2.5">
                <Phone className="size-4 shrink-0 text-[#EAB308]" aria-hidden="true" />
                <a href="tel:+254700000000" className="hover:text-white">
                  +254 700 000 000
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="border-t border-white/10">
          <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-4 py-6 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
            <p>© 2027 Pinecrest Academy. All rights reserved.</p>
            <p>School Management System · Version 1</p>
          </div>
        </div>
      </footer>
    </div>
  )
}

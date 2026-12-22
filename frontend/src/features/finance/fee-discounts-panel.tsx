import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDateTime } from '@/lib/format'

import { ActiveStatusBadge } from './finance-badges'
import { FeeDiscountFormDialog } from './fee-dialogs'
import { useCurrency, useFeeDiscounts, useYearTerms } from './finance-lookups'
import { formatDiscountValue } from './finance-rules'

type AcademicYear = components['schemas']['AcademicYearResponse']
type FeeDiscount = components['schemas']['FeeDiscountResponse']

export function FeeDiscountsPanel({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('finance.fees.manage') ?? false
  const currency = useCurrency()
  const queryClient = useQueryClient()

  const [studentId, setStudentId] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const [createOpen, setCreateOpen] = useState(false)

  const studentsQuery = useStudentsList()
  const termsQuery = useYearTerms(year.id)
  const discountsQuery = useFeeDiscounts(
    {
      studentId: studentId || undefined,
      yearId: year.id,
      active: activeFilter === '' ? undefined : activeFilter === 'true',
    },
    true,
  )
  const students = studentsQuery.data ?? []
  const terms = termsQuery.data ?? []
  const discounts = discountsQuery.data ?? []

  const toggleMutation = useMutation({
    mutationFn: async (discount: FeeDiscount) => {
      const { data } = await api.PATCH('/api/v1/fee-discounts/{discount_id}', {
        params: { path: { discount_id: discount.id } },
        body: { is_active: !discount.is_active },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (discount) => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(
        discount.is_active ? 'Discount activated.' : 'Discount deactivated.',
      )
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const termLabel = (termId: string | null) => {
    if (!termId) {
      return 'Whole year'
    }
    const term = terms.find((row) => row.id === termId)
    return term ? `Term ${term.term_number} · ${term.name}` : 'Term'
  }

  const hasFilters = studentId !== '' || activeFilter !== ''

  const columns: DataTableColumn<FeeDiscount>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (discount) => studentLabel(students, discount.student_id),
    },
    {
      key: 'value',
      header: 'Discount',
      cell: (discount) => (
        <span className="font-medium">
          {formatDiscountValue(
            discount.discount_type,
            discount.discount_value,
            currency,
          )}
        </span>
      ),
    },
    {
      key: 'scope',
      header: 'Applies to',
      cell: (discount) => `${year.name} · ${termLabel(discount.academic_term_id)}`,
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'whitespace-normal',
      cell: (discount) => discount.reason,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (discount) => <ActiveStatusBadge active={discount.is_active} />,
    },
    {
      key: 'approved',
      header: 'Approved',
      cell: (discount) => formatDateTime(discount.approved_at),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (discount) =>
        canManage ? (
          <Button
            variant="outline"
            size="sm"
            disabled={toggleMutation.isPending}
            onClick={() => toggleMutation.mutate(discount)}
          >
            {discount.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        ) : null,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Fee discounts · {year.name}</CardTitle>
        <CardDescription>
          Discounts apply when a new invoice is generated for a matching student, year
          and term. Changes do not alter existing invoices.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New discount
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap">
          <Select
            aria-label="Filter by student"
            className="lg:w-72"
            value={studentId}
            onChange={(event) => setStudentId(event.target.value)}
          >
            <option value="">All students</option>
            {students.map((student) => (
              <option key={student.id} value={student.id}>
                {studentLabel(students, student.id)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by status"
            className="lg:w-44"
            value={activeFilter}
            onChange={(event) => setActiveFilter(event.target.value)}
          >
            <option value="">All statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </Select>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setStudentId('')
                setActiveFilter('')
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <DataTable
          columns={columns}
          rows={discounts}
          getRowId={(discount) => discount.id}
          isLoading={discountsQuery.isLoading || studentsQuery.isLoading}
          error={
            discountsQuery.error
              ? getErrorMessage(discountsQuery.error)
              : studentsQuery.error
                ? getErrorMessage(studentsQuery.error)
                : null
          }
          emptyMessage={
            hasFilters
              ? 'No discounts match these filters.'
              : `No fee discounts for ${year.name} yet.`
          }
        />
      </CardContent>

      {createOpen ? (
        <FeeDiscountFormDialog
          year={year}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

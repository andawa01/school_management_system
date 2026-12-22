import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'

type InvoiceStatus = 'DRAFT' | 'ISSUED' | 'PARTIALLY_PAID' | 'PAID' | 'OVERDUE' | 'VOID'
type PaymentStatus = 'PENDING' | 'COMPLETED' | 'PARTIALLY_REVERSED' | 'REVERSED' | 'FAILED'
type RefundStatus = 'PENDING' | 'APPROVED' | 'COMPLETED' | 'FAILED' | 'REJECTED'
type AdjustmentRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED'
type AdjustmentRequestType = 'REVERSAL' | 'CORRECTION'

export function useYearTerms(yearId: string) {
  return useQuery({
    queryKey: ['academics', 'terms', yearId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/academic-years/{year_id}/terms', {
        params: { path: { year_id: yearId } },
      })
      return data ?? []
    },
    enabled: Boolean(yearId),
  })
}

export function useGradeLevels(enabled = true) {
  return useQuery({
    queryKey: ['academics', 'grade-levels'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grade-levels')
      return data ?? []
    },
    enabled,
  })
}

export function useSchoolSettings() {
  return useQuery({
    queryKey: ['settings', 'school'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/settings/school')
      return data
    },
  })
}

/** The school currency code, with a fallback when the profile is not set. */
export function useCurrency(): string {
  const query = useSchoolSettings()
  return query.data?.currency_code ?? 'KES'
}

export function useFeeCategories(enabled = true) {
  return useQuery({
    queryKey: ['finance', 'fee-categories'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/fee-categories')
      return data ?? []
    },
    enabled,
  })
}

export function useFeeStructures(yearId?: string) {
  return useQuery({
    queryKey: ['finance', 'fee-structures', yearId ?? 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/fee-structures', {
        params: { query: { academic_year_id: yearId || undefined } },
      })
      return data ?? []
    },
  })
}

export function useFeeDiscounts(
  filters: { studentId?: string; yearId?: string; active?: boolean } = {},
  enabled = true,
) {
  const { studentId, yearId, active } = filters
  return useQuery({
    queryKey: [
      'finance',
      'fee-discounts',
      studentId ?? '',
      yearId ?? '',
      active === undefined ? '' : String(active),
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/fee-discounts', {
        params: {
          query: {
            student_id: studentId || undefined,
            academic_year_id: yearId || undefined,
            is_active: active,
          },
        },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useInvoices(
  filters: {
    studentId?: string
    yearId?: string
    termId?: string
    status?: InvoiceStatus
  } = {},
  enabled = true,
) {
  const { studentId, yearId, termId, status } = filters
  return useQuery({
    queryKey: [
      'finance',
      'invoices',
      studentId ?? '',
      yearId ?? '',
      termId ?? '',
      status ?? '',
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/invoices', {
        params: {
          query: {
            student_id: studentId || undefined,
            academic_year_id: yearId || undefined,
            academic_term_id: termId || undefined,
            status,
          },
        },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useInvoice(invoiceId: string) {
  return useQuery({
    queryKey: ['finance', 'invoices', 'one', invoiceId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/invoices/{invoice_id}', {
        params: { path: { invoice_id: invoiceId } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(invoiceId),
  })
}

export function usePayments(
  filters: { studentId?: string; status?: PaymentStatus; methodId?: string } = {},
) {
  const { studentId, status, methodId } = filters
  return useQuery({
    queryKey: [
      'finance',
      'payments',
      studentId ?? '',
      status ?? '',
      methodId ?? '',
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/payments', {
        params: {
          query: {
            student_id: studentId || undefined,
            status,
            payment_method_id: methodId || undefined,
          },
        },
      })
      return data ?? []
    },
  })
}

export function usePayment(paymentId: string) {
  return useQuery({
    queryKey: ['finance', 'payments', 'one', paymentId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/payments/{payment_id}', {
        params: { path: { payment_id: paymentId } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(paymentId),
  })
}

export function usePaymentMethods(enabled = true) {
  return useQuery({
    queryKey: ['finance', 'payment-methods'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/payment-methods')
      return data ?? []
    },
    enabled,
  })
}

export function useRefunds(
  filters: { paymentId?: string; status?: RefundStatus } = {},
  enabled = true,
) {
  const { paymentId, status } = filters
  return useQuery({
    queryKey: ['finance', 'refunds', paymentId ?? '', status ?? ''],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/refunds', {
        params: {
          query: {
            payment_id: paymentId || undefined,
            status,
          },
        },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useAdjustmentRequests(
  filters: {
    paymentId?: string
    status?: AdjustmentRequestStatus
    requestType?: AdjustmentRequestType
  } = {},
  enabled = true,
) {
  const { paymentId, status, requestType } = filters
  return useQuery({
    queryKey: [
      'finance',
      'adjustment-requests',
      paymentId ?? '',
      status ?? '',
      requestType ?? '',
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/payment-adjustment-requests', {
        params: {
          query: {
            payment_id: paymentId || undefined,
            status,
            request_type: requestType,
          },
        },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useStudentEnrollments(studentId: string, yearId: string) {
  return useQuery({
    queryKey: ['enrollments', 'student', studentId, yearId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/enrollments', {
        params: {
          query: {
            student_id: studentId,
            academic_year_id: yearId,
            status: 'ENROLLED',
          },
        },
      })
      return data ?? []
    },
    enabled: Boolean(studentId) && Boolean(yearId),
  })
}

import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import { PAGE_SIZE, totalFromResponse } from '@/api/pagination'

type InvoiceStatus = 'DRAFT' | 'ISSUED' | 'PARTIALLY_PAID' | 'PAID' | 'OVERDUE' | 'VOID'
type PaymentStatus =
  'PENDING' | 'COMPLETED' | 'PARTIALLY_REVERSED' | 'REVERSED' | 'FAILED'
type RefundStatus = 'PENDING' | 'APPROVED' | 'COMPLETED' | 'FAILED' | 'REJECTED'
type AdjustmentRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED'
type AdjustmentRequestType = 'REVERSAL' | 'CORRECTION'

export function usePagedFeeCategories(
  filters: { search?: string; page?: number } = {},
  enabled = true,
) {
  const { search, page = 1 } = filters
  return useQuery({
    queryKey: ['finance', 'fee-categories', 'paged', search ?? '', page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/fee-categories', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled,
  })
}

export function usePagedFeeStructures(
  filters: { yearId?: string; search?: string; page?: number } = {},
) {
  const { yearId, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'fee-structures',
      'paged',
      yearId ?? 'all',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/fee-structures', {
        params: {
          query: {
            academic_year_id: yearId || undefined,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

export function usePagedFeeDiscounts(
  filters: {
    studentId?: string
    yearId?: string
    active?: boolean
    search?: string
    page?: number
  } = {},
) {
  const { studentId, yearId, active, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'fee-discounts',
      'paged',
      studentId ?? '',
      yearId ?? '',
      active === undefined ? '' : String(active),
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/fee-discounts', {
        params: {
          query: {
            student_id: studentId || undefined,
            academic_year_id: yearId || undefined,
            is_active: active,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

export function usePagedInvoices(
  filters: {
    studentId?: string
    yearId?: string
    termId?: string
    status?: InvoiceStatus
    search?: string
    page?: number
  } = {},
  enabled = true,
) {
  const { studentId, yearId, termId, status, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'invoices',
      'paged',
      studentId ?? '',
      yearId ?? '',
      termId ?? '',
      status ?? '',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/invoices', {
        params: {
          query: {
            student_id: studentId || undefined,
            academic_year_id: yearId || undefined,
            academic_term_id: termId || undefined,
            status,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled,
  })
}

export function usePagedPayments(
  filters: {
    studentId?: string
    status?: PaymentStatus
    methodId?: string
    search?: string
    page?: number
  } = {},
) {
  const { studentId, status, methodId, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'payments',
      'paged',
      studentId ?? '',
      status ?? '',
      methodId ?? '',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/payments', {
        params: {
          query: {
            student_id: studentId || undefined,
            status,
            payment_method_id: methodId || undefined,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

export function usePagedPaymentMethods(
  filters: { search?: string; page?: number } = {},
  enabled = true,
) {
  const { search, page = 1 } = filters
  return useQuery({
    queryKey: ['finance', 'payment-methods', 'paged', search ?? '', page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/payment-methods', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled,
  })
}

export function usePagedRefunds(
  filters: {
    paymentId?: string
    status?: RefundStatus
    search?: string
    page?: number
  } = {},
  enabled = true,
) {
  const { paymentId, status, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'refunds',
      'paged',
      paymentId ?? '',
      status ?? '',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/refunds', {
        params: {
          query: {
            payment_id: paymentId || undefined,
            status,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled,
  })
}

export function usePagedAdjustmentRequests(
  filters: {
    paymentId?: string
    status?: AdjustmentRequestStatus
    requestType?: AdjustmentRequestType
    search?: string
    page?: number
  } = {},
) {
  const { paymentId, status, requestType, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'finance',
      'adjustment-requests',
      'paged',
      paymentId ?? '',
      status ?? '',
      requestType ?? '',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/payment-adjustment-requests', {
        params: {
          query: {
            payment_id: paymentId || undefined,
            status,
            request_type: requestType,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

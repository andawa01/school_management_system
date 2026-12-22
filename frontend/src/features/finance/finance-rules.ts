export const INVOICE_STATUS_VALUES = [
  'DRAFT',
  'ISSUED',
  'PARTIALLY_PAID',
  'PAID',
  'OVERDUE',
  'VOID',
] as const

export const PAYMENT_STATUS_VALUES = [
  'PENDING',
  'COMPLETED',
  'PARTIALLY_REVERSED',
  'REVERSED',
  'FAILED',
] as const

export const REFUND_STATUS_VALUES = [
  'PENDING',
  'APPROVED',
  'COMPLETED',
  'FAILED',
  'REJECTED',
] as const

export const ADJUSTMENT_REQUEST_STATUS_VALUES = [
  'PENDING',
  'APPROVED',
  'REJECTED',
] as const

export const ADJUSTMENT_REQUEST_TYPE_VALUES = ['REVERSAL', 'CORRECTION'] as const

export const INVOICE_ADJUSTMENT_TYPE_VALUES = [
  'DISCOUNT',
  'CREDIT',
  'ADDITIONAL_CHARGE',
] as const

export const DISCOUNT_TYPE_VALUES = ['PERCENTAGE', 'FIXED_AMOUNT'] as const

/** A positive money string with at most two decimal places. */
export const MONEY_PATTERN = /^\d+(\.\d{1,2})?$/

export function formatMoney(
  value: string | number,
  currency: string,
  options: { showCurrency?: boolean } = {},
): string {
  const amount = typeof value === 'string' ? Number(value) : value
  if (!Number.isFinite(amount)) {
    return String(value)
  }
  const { showCurrency = true } = options
  try {
    return new Intl.NumberFormat(undefined, {
      style: showCurrency ? 'currency' : 'decimal',
      currency: showCurrency ? currency : undefined,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(amount)
  } catch {
    const text = amount.toFixed(2)
    return showCurrency ? `${currency} ${text}` : text
  }
}

export function formatDiscountValue(
  type: string,
  value: string,
  currency: string,
): string {
  if (type === 'PERCENTAGE') {
    return `${Number(value)}%`
  }
  return formatMoney(value, currency)
}

export function formatInvoiceAdjustmentType(type: string): string {
  if (type === 'ADDITIONAL_CHARGE') {
    return 'Additional charge'
  }
  if (type === 'DISCOUNT') {
    return 'Discount'
  }
  if (type === 'CREDIT') {
    return 'Credit'
  }
  return type
}

export function formatAdjustmentRequestType(type: string): string {
  if (type === 'REVERSAL') {
    return 'Reversal'
  }
  if (type === 'CORRECTION') {
    return 'Correction'
  }
  return type
}

/** Return a date string `days` after the given ISO date string. */
export function addDaysIso(isoDate: string, days: number): string {
  const date = new Date(`${isoDate}T00:00:00`)
  if (Number.isNaN(date.getTime())) {
    return isoDate
  }
  date.setDate(date.getDate() + days)
  const offset = date.getTimezoneOffset() * 60000
  return new Date(date.getTime() - offset).toISOString().slice(0, 10)
}

export function canReviewAs(
  userId: string | undefined,
  requestedBy: string,
): boolean {
  return Boolean(userId) && userId !== requestedBy
}

export function isPositiveMoney(value: string): boolean {
  return MONEY_PATTERN.test(value) && Number(value) > 0
}

export function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

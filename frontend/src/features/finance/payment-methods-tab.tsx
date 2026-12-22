import { useState } from 'react'
import { Plus } from 'lucide-react'

import { getErrorMessage } from '@/api/client'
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
import { useAuth } from '@/features/auth/use-auth'

import { ActiveStatusBadge } from './finance-badges'
import { usePaymentMethods } from './finance-lookups'
import { PaymentMethodFormDialog } from './payment-dialogs'

type PaymentMethod = components['schemas']['PaymentMethodResponse']

export function PaymentMethodsTab() {
  const { user } = useAuth()
  const canRecord = user?.permissions.includes('finance.payment.record') ?? false
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<PaymentMethod | null>(null)

  const methodsQuery = usePaymentMethods()
  const methods = methodsQuery.data ?? []

  const columns: DataTableColumn<PaymentMethod>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (method) => <span className="font-medium">{method.name}</span>,
    },
    {
      key: 'code',
      header: 'Code',
      cell: (method) => method.code,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (method) => <ActiveStatusBadge active={method.is_active} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (method) =>
        canRecord ? (
          <Button variant="outline" size="sm" onClick={() => setEditing(method)}>
            Edit
          </Button>
        ) : null,
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Payment methods</CardTitle>
        <CardDescription>
          Channels available when you record a manual payment.
        </CardDescription>
        {canRecord ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New method
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={methods}
          getRowId={(method) => method.id}
          isLoading={methodsQuery.isLoading}
          error={methodsQuery.error ? getErrorMessage(methodsQuery.error) : null}
          emptyMessage="No payment methods yet. Add one before you record payments."
        />
      </CardContent>

      {createOpen ? (
        <PaymentMethodFormDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
      {editing ? (
        <PaymentMethodFormDialog
          method={editing}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditing(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

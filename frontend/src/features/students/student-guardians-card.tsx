import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { personName } from '@/features/people/person-form'

type GuardianLink = components['schemas']['StudentGuardianResponse']
type Guardian = components['schemas']['GuardianResponse']

const linkSchema = z.object({
  guardian_id: z.string(),
  relationship: z
    .string()
    .trim()
    .min(1, 'Enter the relationship.')
    .max(50, 'Use 50 characters or fewer.'),
  is_primary: z.boolean(),
  is_emergency_contact: z.boolean(),
  can_receive_notifications: z.boolean(),
})

const addLinkSchema = linkSchema.refine((values) => values.guardian_id !== '', {
  message: 'Choose a guardian.',
  path: ['guardian_id'],
})

type LinkValues = z.infer<typeof linkSchema>

function YesNo({ value }: { value: boolean }) {
  return <span className="text-sm text-muted-foreground">{value ? 'Yes' : 'No'}</span>
}

function GuardianLinkDialog({
  studentId,
  link,
  takeExistingGuardianIds,
  open,
  onOpenChange,
}: {
  studentId: string
  link?: GuardianLink
  takeExistingGuardianIds: string[]
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = link !== undefined

  const guardiansQuery = useQuery({
    queryKey: ['guardians', 'options'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/guardians')
      return data ?? []
    },
    enabled: open && !isEdit,
  })
  const availableGuardians = (guardiansQuery.data ?? []).filter(
    (guardian) => !takeExistingGuardianIds.includes(guardian.id),
  )

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LinkValues>({
    resolver: zodResolver(isEdit ? linkSchema : addLinkSchema),
    defaultValues: {
      guardian_id: link?.guardian_id ?? '',
      relationship: link?.relationship ?? '',
      is_primary: link?.is_primary ?? false,
      is_emergency_contact: link?.is_emergency_contact ?? false,
      can_receive_notifications: link?.can_receive_notifications ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: LinkValues) => {
      const flags = {
        relationship: values.relationship,
        is_primary: values.is_primary,
        is_emergency_contact: values.is_emergency_contact,
        can_receive_notifications: values.can_receive_notifications,
      }
      if (link) {
        const { data } = await api.PATCH('/api/v1/student-guardians/{link_id}', {
          params: { path: { link_id: link.id } },
          body: flags,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/students/{student_id}/guardians', {
        params: { path: { student_id: studentId } },
        body: { ...flags, guardian_id: values.guardian_id },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['students', studentId, 'guardians'],
      })
      void queryClient.invalidateQueries({ queryKey: ['guardians'] })
      toast.success(link ? 'Guardian link updated.' : 'Guardian linked to student.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{isEdit ? 'Edit guardian link' : 'Link a guardian'}</DialogTitle>
          <DialogDescription>
            {isEdit && link
              ? `${personName(link.guardian.person)} is linked as ${link.relationship}.`
              : 'Link an existing guardian to this student. Only one guardian can be primary.'}
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          {!isEdit ? (
            <FormField
              label="Guardian"
              htmlFor="link-guardian"
              error={errors.guardian_id?.message}
              hint={
                availableGuardians.length === 0 && !guardiansQuery.isLoading
                  ? 'No guardians are available. Create one on the Guardians page first.'
                  : undefined
              }
              required
            >
              <Select
                id="link-guardian"
                disabled={guardiansQuery.isLoading}
                {...register('guardian_id')}
              >
                <option value="">
                  {guardiansQuery.isLoading
                    ? 'Loading guardians...'
                    : 'Choose a guardian'}
                </option>
                {availableGuardians.map((guardian: Guardian) => (
                  <option key={guardian.id} value={guardian.id}>
                    {personName(guardian.person)}
                    {guardian.person.phone ? ` · ${guardian.person.phone}` : ''}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          <FormField
            label="Relationship"
            htmlFor="link-relationship"
            error={errors.relationship?.message}
            hint="For example: Mother, Father or Uncle."
            required
          >
            <Input
              id="link-relationship"
              autoFocus={isEdit}
              {...register('relationship')}
            />
          </FormField>

          <div className="space-y-2.5 rounded-md border p-3">
            <div className="flex items-start gap-2.5">
              <input
                id="link-primary"
                type="checkbox"
                className="mt-0.5 size-4 rounded border-input accent-primary"
                {...register('is_primary')}
              />
              <Label htmlFor="link-primary" className="cursor-pointer">
                Primary guardian
              </Label>
            </div>
            <div className="flex items-start gap-2.5">
              <input
                id="link-emergency"
                type="checkbox"
                className="mt-0.5 size-4 rounded border-input accent-primary"
                {...register('is_emergency_contact')}
              />
              <Label htmlFor="link-emergency" className="cursor-pointer">
                Emergency contact
              </Label>
            </div>
            <div className="flex items-start gap-2.5">
              <input
                id="link-notifications"
                type="checkbox"
                className="mt-0.5 size-4 rounded border-input accent-primary"
                {...register('can_receive_notifications')}
              />
              <Label htmlFor="link-notifications" className="cursor-pointer">
                Can receive notifications
              </Label>
            </div>
          </div>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              {isEdit ? 'Save changes' : 'Link guardian'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function StudentGuardiansCard({
  studentId,
  canUpdate,
}: {
  studentId: string
  canUpdate: boolean
}) {
  const queryClient = useQueryClient()
  const [dialog, setDialog] = useState<
    { mode: 'add' } | { mode: 'edit'; link: GuardianLink } | null
  >(null)
  const [removeTarget, setRemoveTarget] = useState<GuardianLink | null>(null)
  const [removeError, setRemoveError] = useState<string | null>(null)

  const linksQuery = useQuery({
    queryKey: ['students', studentId, 'guardians'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/students/{student_id}/guardians', {
        params: { path: { student_id: studentId } },
      })
      return data ?? []
    },
    enabled: Boolean(studentId),
  })
  const links = linksQuery.data ?? []

  const removeMutation = useMutation({
    mutationFn: async (link: GuardianLink) => {
      await api.DELETE('/api/v1/student-guardians/{link_id}', {
        params: { path: { link_id: link.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['students', studentId, 'guardians'],
      })
      void queryClient.invalidateQueries({ queryKey: ['guardians'] })
      toast.success('Guardian link removed.')
      setRemoveTarget(null)
      setRemoveError(null)
    },
    onError: (error) => {
      setRemoveError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<GuardianLink>[] = [
    {
      key: 'guardian',
      header: 'Guardian',
      cell: (link) => (
        <div className="space-y-0.5">
          <p className="font-medium">{personName(link.guardian.person)}</p>
          <p className="text-xs text-muted-foreground">
            {[link.guardian.person.phone, link.guardian.person.email]
              .filter(Boolean)
              .join(' · ') || 'No contact details'}
          </p>
        </div>
      ),
    },
    {
      key: 'relationship',
      header: 'Relationship',
      cell: (link) => link.relationship,
    },
    {
      key: 'primary',
      header: 'Primary',
      cell: (link) =>
        link.is_primary ? (
          <Badge
            variant="outline"
            className="border-transparent bg-amber-100 text-amber-800"
          >
            Primary
          </Badge>
        ) : (
          '—'
        ),
    },
    {
      key: 'emergency',
      header: 'Emergency contact',
      cell: (link) => <YesNo value={link.is_emergency_contact} />,
    },
    {
      key: 'notifications',
      header: 'Notifications',
      cell: (link) => <YesNo value={link.can_receive_notifications} />,
    },
  ]

  if (canUpdate) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (link) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit link with ${personName(link.guardian.person)}`}
            onClick={() => setDialog({ mode: 'edit', link })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Remove link with ${personName(link.guardian.person)}`}
            onClick={() => {
              setRemoveError(null)
              setRemoveTarget(link)
            }}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </div>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Guardians</CardTitle>
        <CardDescription>
          Parents and guardians linked to this student. The primary guardian comes
          first.
        </CardDescription>
        {canUpdate ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setDialog({ mode: 'add' })}>
              <Plus aria-hidden="true" />
              Link guardian
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={links}
          getRowId={(link) => link.id}
          isLoading={linksQuery.isLoading}
          error={linksQuery.error ? getErrorMessage(linksQuery.error) : null}
          emptyMessage="No guardians linked to this student yet."
        />
      </CardContent>

      {dialog ? (
        <GuardianLinkDialog
          key={dialog.mode === 'edit' ? dialog.link.id : 'new'}
          studentId={studentId}
          link={dialog.mode === 'edit' ? dialog.link : undefined}
          takeExistingGuardianIds={links.map((link) => link.guardian_id)}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={removeTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setRemoveTarget(null)
            setRemoveError(null)
          }
        }}
        title="Remove guardian link"
        description={
          removeTarget
            ? `Remove ${personName(removeTarget.guardian.person)} (${removeTarget.relationship}) from this student? The guardian record is kept.`
            : ''
        }
        confirmLabel="Remove"
        onConfirm={() => {
          if (removeTarget) {
            removeMutation.mutate(removeTarget)
          }
        }}
        isPending={removeMutation.isPending}
        error={removeError}
      />
    </Card>
  )
}

import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import {
  emptyPersonValues,
  personBody,
  personSchema,
  personValuesFrom,
} from '@/features/people/person-form'
import { PersonFields } from '@/features/people/person-fields'

type Guardian = components['schemas']['GuardianResponse']

const guardianSchema = personSchema.extend({
  occupation: z.string().trim().max(100, 'Use 100 characters or fewer.'),
})

type GuardianValues = z.infer<typeof guardianSchema>

export function GuardianFormDialog({
  guardian,
  open,
  onOpenChange,
}: {
  guardian?: Guardian
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<GuardianValues>({
    resolver: zodResolver(guardianSchema),
    defaultValues: guardian
      ? {
          ...personValuesFrom(guardian.person),
          occupation: guardian.occupation ?? '',
        }
      : { ...emptyPersonValues(), occupation: '' },
  })

  const mutation = useMutation({
    mutationFn: async (values: GuardianValues) => {
      const body = {
        ...personBody(values),
        occupation: values.occupation || null,
      }
      if (guardian) {
        const { data } = await api.PATCH('/api/v1/guardians/{guardian_id}', {
          params: { path: { guardian_id: guardian.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/guardians', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['guardians'] })
      toast.success(guardian ? 'Guardian updated.' : 'Guardian created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{guardian ? 'Edit guardian' : 'New guardian'}</DialogTitle>
          <DialogDescription>
            {guardian
              ? 'Update the guardian details.'
              : 'Add a guardian, then link them to a student from the student page.'}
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

          <PersonFields
            register={register}
            errors={errors}
            idPrefix="guardian"
            autoFocus
          />

          <FormField
            label="Occupation"
            htmlFor="guardian-occupation"
            error={errors.occupation?.message}
            hint="Optional."
          >
            <Input id="guardian-occupation" {...register('occupation')} />
          </FormField>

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
              {guardian ? 'Save changes' : 'Create guardian'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

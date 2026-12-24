import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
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
import { useAuth } from '@/features/auth/use-auth'
import {
  emptyPersonValues,
  personBody,
  personSchema,
  personValuesFrom,
  type PersonValues,
} from '@/features/people/person-form'
import { PersonFields } from '@/features/people/person-fields'

type ProfilePerson = components['schemas']['UserPersonResponse']

export function ProfileEditDialog({
  person,
  open,
  onOpenChange,
}: {
  person: ProfilePerson | null
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { user, setUser } = useAuth()
  const isNew = person === null
  const defaultValues = person ? personValuesFrom(person) : emptyPersonValues()
  if (!defaultValues.email && user?.email) {
    defaultValues.email = user.email
  }

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<PersonValues>({
    resolver: zodResolver(personSchema),
    defaultValues,
  })

  const mutation = useMutation({
    mutationFn: async (values: PersonValues) => {
      const { data } = await api.PATCH('/api/v1/auth/me', {
        body: personBody(values),
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (saved) => {
      setUser(saved)
      toast.success(isNew ? 'Profile created.' : 'Profile updated.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{isNew ? 'Add personal details' : 'Edit profile'}</DialogTitle>
          <DialogDescription>
            {isNew
              ? 'Add your personal details. They will be linked to your account.'
              : 'Update your personal details. Your login email does not change.'}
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
            idPrefix="profile"
            autoFocus
          />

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
              {isNew ? 'Save details' : 'Save changes'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

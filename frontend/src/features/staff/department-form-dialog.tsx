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
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

type Department = components['schemas']['DepartmentResponse']

const departmentSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a department name.')
    .max(100, 'Use 100 characters or fewer.'),
  description: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  is_active: z.boolean(),
})

type DepartmentValues = z.infer<typeof departmentSchema>

export function DepartmentFormDialog({
  department,
  open,
  onOpenChange,
}: {
  department?: Department
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<DepartmentValues>({
    resolver: zodResolver(departmentSchema),
    defaultValues: {
      name: department?.name ?? '',
      description: department?.description ?? '',
      is_active: department?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: DepartmentValues) => {
      const body = {
        name: values.name,
        description: values.description || null,
        is_active: values.is_active,
      }
      if (department) {
        const { data } = await api.PATCH('/api/v1/departments/{department_id}', {
          params: { path: { department_id: department.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/departments', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['departments'] })
      void queryClient.invalidateQueries({ queryKey: ['staff'] })
      toast.success(department ? 'Department updated.' : 'Department created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{department ? 'Edit department' : 'New department'}</DialogTitle>
          <DialogDescription>
            Departments group staff records. Inactive departments stay in history.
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

          <FormField
            label="Name"
            htmlFor="department-name"
            error={errors.name?.message}
            required
          >
            <Input id="department-name" autoFocus {...register('name')} />
          </FormField>

          <FormField
            label="Description"
            htmlFor="department-description"
            error={errors.description?.message}
            hint="Optional."
          >
            <Textarea
              id="department-description"
              rows={2}
              {...register('description')}
            />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="department-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="department-active" className="cursor-pointer">
                Active department
              </Label>
              <p className="text-xs text-muted-foreground">
                Clear this box to stop new staff from choosing this department.
              </p>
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
              {department ? 'Save changes' : 'Create department'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

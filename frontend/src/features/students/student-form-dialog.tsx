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
import { Select } from '@/components/ui/select'
import {
  emptyPersonValues,
  personBody,
  personSchema,
  personValuesFrom,
} from '@/features/people/person-form'
import { PersonFields } from '@/features/people/person-fields'
import { todayIsoDate } from '@/lib/format'

type Student = components['schemas']['StudentResponse']

const studentSchema = personSchema
  .extend({
    admission_number: z.string().trim().max(40, 'Use 40 characters or fewer.'),
    admission_date: z.string().min(1, 'Choose an admission date.'),
    status: z.enum(['ACTIVE', 'INACTIVE']),
  })
  .refine(
    (values) =>
      !values.date_of_birth ||
      !values.admission_date ||
      values.date_of_birth < values.admission_date,
    {
      message: 'The date of birth must be before the admission date.',
      path: ['date_of_birth'],
    },
  )

type StudentValues = z.infer<typeof studentSchema>

export function StudentFormDialog({
  student,
  open,
  onOpenChange,
}: {
  student?: Student
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isArchived = student?.status === 'ARCHIVED'

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<StudentValues>({
    resolver: zodResolver(studentSchema),
    defaultValues: student
      ? {
          ...personValuesFrom(student.person),
          admission_number: student.admission_number,
          admission_date: student.admission_date,
          status: student.status === 'ACTIVE' ? 'ACTIVE' : 'INACTIVE',
        }
      : {
          ...emptyPersonValues(),
          admission_number: '',
          admission_date: todayIsoDate(),
          status: 'ACTIVE',
        },
  })

  const mutation = useMutation({
    mutationFn: async (values: StudentValues) => {
      const person = personBody(values)
      if (student) {
        const { data } = await api.PATCH('/api/v1/students/{student_id}', {
          params: { path: { student_id: student.id } },
          body: {
            ...person,
            admission_date: values.admission_date,
            ...(isArchived ? {} : { status: values.status }),
          },
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/students', {
        body: {
          ...person,
          admission_number: values.admission_number || null,
          admission_date: values.admission_date,
          status: values.status,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ['students'] })
      toast.success(
        student
          ? 'Student updated.'
          : `Student created. Admission number: ${saved.admission_number}`,
      )
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{student ? 'Edit student' : 'New student'}</DialogTitle>
          <DialogDescription>
            {student
              ? 'Update the student details. The admission number cannot be changed.'
              : 'Add a student record. The admission number is generated automatically unless you enter one.'}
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
            idPrefix="student"
            autoFocus
          />

          {student ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Admission number"
                htmlFor="student-admission-number"
                hint="The admission number cannot be changed."
              >
                <Input
                  id="student-admission-number"
                  value={student.admission_number}
                  readOnly
                  disabled
                />
              </FormField>
              <FormField
                label="Admission date"
                htmlFor="student-admission-date"
                error={errors.admission_date?.message}
                required
              >
                <Input
                  id="student-admission-date"
                  type="date"
                  {...register('admission_date')}
                />
              </FormField>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Admission number"
                htmlFor="student-admission-number"
                error={errors.admission_number?.message}
                hint="Optional. Leave empty to generate the next number automatically. Enter a number only to keep a legacy number."
              >
                <Input
                  id="student-admission-number"
                  placeholder="Generated automatically"
                  {...register('admission_number')}
                />
              </FormField>
              <FormField
                label="Admission date"
                htmlFor="student-admission-date"
                error={errors.admission_date?.message}
                required
              >
                <Input
                  id="student-admission-date"
                  type="date"
                  {...register('admission_date')}
                />
              </FormField>
            </div>
          )}

          {isArchived ? (
            <Alert>
              <AlertDescription>
                This student is archived. The status cannot be changed in this form.
              </AlertDescription>
            </Alert>
          ) : (
            <FormField
              label="Status"
              htmlFor="student-status"
              error={errors.status?.message}
            >
              <Select id="student-status" {...register('status')}>
                <option value="ACTIVE">Active</option>
                <option value="INACTIVE">Inactive</option>
              </Select>
            </FormField>
          )}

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
              {student ? 'Save changes' : 'Create student'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

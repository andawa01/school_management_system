import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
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

type Staff = components['schemas']['StaffResponse']

const EMPLOYMENT_TYPES = ['FULL_TIME', 'PART_TIME', 'CONTRACT', 'VOLUNTEER'] as const
type EmploymentType = (typeof EMPLOYMENT_TYPES)[number]

const EMPLOYMENT_STATUSES = ['ACTIVE', 'ON_LEAVE', 'SUSPENDED', 'TERMINATED'] as const
type EmploymentStatus = (typeof EMPLOYMENT_STATUSES)[number]

const staffSchema = personSchema.extend({
  employee_number: z
    .string()
    .trim()
    .min(1, 'Enter an employee number.')
    .max(40, 'Use 40 characters or fewer.'),
  department_id: z.string(),
  job_title: z
    .string()
    .trim()
    .min(1, 'Enter a job title.')
    .max(100, 'Use 100 characters or fewer.'),
  employment_type: z.enum(EMPLOYMENT_TYPES),
  employment_status: z.enum(EMPLOYMENT_STATUSES),
  hire_date: z.string().min(1, 'Choose a hire date.'),
})

type StaffValues = z.infer<typeof staffSchema>

export function StaffFormDialog({
  staff,
  open,
  onOpenChange,
}: {
  staff?: Staff
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()

  const departmentsQuery = useQuery({
    queryKey: ['departments'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/departments')
      return data ?? []
    },
  })
  const departments = departmentsQuery.data ?? []

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<StaffValues>({
    resolver: zodResolver(staffSchema),
    defaultValues: staff
      ? {
          ...personValuesFrom(staff.person),
          employee_number: staff.employee_number,
          department_id: staff.department?.id ?? '',
          job_title: staff.job_title,
          employment_type: staff.employment_type as EmploymentType,
          employment_status: staff.employment_status as EmploymentStatus,
          hire_date: staff.hire_date,
        }
      : {
          ...emptyPersonValues(),
          employee_number: '',
          department_id: '',
          job_title: '',
          employment_type: 'FULL_TIME',
          employment_status: 'ACTIVE',
          hire_date: todayIsoDate(),
        },
  })

  const mutation = useMutation({
    mutationFn: async (values: StaffValues) => {
      const body = {
        ...personBody(values),
        department_id: values.department_id || null,
        job_title: values.job_title,
        employment_type: values.employment_type,
        employment_status: values.employment_status,
        hire_date: values.hire_date,
      }
      if (staff) {
        const { data } = await api.PATCH('/api/v1/staff/{staff_id}', {
          params: { path: { staff_id: staff.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/staff', {
        body: { ...body, employee_number: values.employee_number },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['staff'] })
      toast.success(staff ? 'Staff member updated.' : 'Staff member created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{staff ? 'Edit staff member' : 'New staff member'}</DialogTitle>
          <DialogDescription>
            {staff
              ? 'Update the staff details. The employee number cannot be changed.'
              : 'Add a staff record. This does not create a login account.'}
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
            idPrefix="staff"
            autoFocus
          />

          <div className="grid gap-4 sm:grid-cols-2">
            {staff ? (
              <FormField
                label="Employee number"
                htmlFor="staff-employee-number"
                hint="The employee number cannot be changed."
              >
                <Input
                  id="staff-employee-number"
                  value={staff.employee_number}
                  readOnly
                  disabled
                />
              </FormField>
            ) : (
              <FormField
                label="Employee number"
                htmlFor="staff-employee-number"
                error={errors.employee_number?.message}
                required
              >
                <Input
                  id="staff-employee-number"
                  placeholder="EMP-001"
                  {...register('employee_number')}
                />
              </FormField>
            )}
            <FormField
              label="Job title"
              htmlFor="staff-job-title"
              error={errors.job_title?.message}
              required
            >
              <Input id="staff-job-title" {...register('job_title')} />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Department"
              htmlFor="staff-department"
              error={errors.department_id?.message}
            >
              <Select
                id="staff-department"
                disabled={departmentsQuery.isLoading}
                {...register('department_id')}
              >
                <option value="">No department</option>
                {departments.map((department) => (
                  <option key={department.id} value={department.id}>
                    {department.name}
                    {department.is_active ? '' : ' (inactive)'}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField
              label="Hire date"
              htmlFor="staff-hire-date"
              error={errors.hire_date?.message}
              required
            >
              <Input id="staff-hire-date" type="date" {...register('hire_date')} />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Employment type"
              htmlFor="staff-employment-type"
              error={errors.employment_type?.message}
            >
              <Select id="staff-employment-type" {...register('employment_type')}>
                <option value="FULL_TIME">Full time</option>
                <option value="PART_TIME">Part time</option>
                <option value="CONTRACT">Contract</option>
                <option value="VOLUNTEER">Volunteer</option>
              </Select>
            </FormField>
            <FormField
              label="Employment status"
              htmlFor="staff-employment-status"
              error={errors.employment_status?.message}
            >
              <Select id="staff-employment-status" {...register('employment_status')}>
                <option value="ACTIVE">Active</option>
                <option value="ON_LEAVE">On leave</option>
                <option value="SUSPENDED">Suspended</option>
                <option value="TERMINATED">Terminated</option>
              </Select>
            </FormField>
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
              {staff ? 'Save changes' : 'Create staff member'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

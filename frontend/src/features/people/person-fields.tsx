import type { FieldErrors, FieldValues, Path, UseFormRegister } from 'react-hook-form'

import { FormField } from '@/components/form-field'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

type PersonFieldName =
  | 'first_name'
  | 'middle_name'
  | 'last_name'
  | 'date_of_birth'
  | 'gender'
  | 'phone'
  | 'email'
  | 'address'

export interface PersonFieldsProps<T extends FieldValues> {
  register: UseFormRegister<T>
  errors: FieldErrors<T>
  idPrefix: string
  autoFocus?: boolean
}

/** Shared person inputs used by student, guardian and staff forms. */
export function PersonFields<T extends FieldValues>({
  register,
  errors,
  idPrefix,
  autoFocus = false,
}: PersonFieldsProps<T>) {
  const errorFor = (name: PersonFieldName): string | undefined => {
    const map = errors as unknown as Record<string, { message?: string } | undefined>
    return map[name]?.message
  }

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-3">
        <FormField
          label="First name"
          htmlFor={`${idPrefix}-first-name`}
          error={errorFor('first_name')}
          required
        >
          <Input
            id={`${idPrefix}-first-name`}
            autoFocus={autoFocus}
            {...register('first_name' as Path<T>)}
          />
        </FormField>
        <FormField
          label="Middle name"
          htmlFor={`${idPrefix}-middle-name`}
          error={errorFor('middle_name')}
          hint="Optional."
        >
          <Input
            id={`${idPrefix}-middle-name`}
            {...register('middle_name' as Path<T>)}
          />
        </FormField>
        <FormField
          label="Last name"
          htmlFor={`${idPrefix}-last-name`}
          error={errorFor('last_name')}
          required
        >
          <Input id={`${idPrefix}-last-name`} {...register('last_name' as Path<T>)} />
        </FormField>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label="Date of birth"
          htmlFor={`${idPrefix}-date-of-birth`}
          error={errorFor('date_of_birth')}
        >
          <Input
            id={`${idPrefix}-date-of-birth`}
            type="date"
            {...register('date_of_birth' as Path<T>)}
          />
        </FormField>
        <FormField
          label="Gender"
          htmlFor={`${idPrefix}-gender`}
          error={errorFor('gender')}
        >
          <Input
            id={`${idPrefix}-gender`}
            placeholder="e.g. Female"
            {...register('gender' as Path<T>)}
          />
        </FormField>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label="Phone"
          htmlFor={`${idPrefix}-phone`}
          error={errorFor('phone')}
        >
          <Input
            id={`${idPrefix}-phone`}
            type="tel"
            placeholder="+254 700 000 000"
            {...register('phone' as Path<T>)}
          />
        </FormField>
        <FormField
          label="Email"
          htmlFor={`${idPrefix}-email`}
          error={errorFor('email')}
        >
          <Input
            id={`${idPrefix}-email`}
            type="email"
            {...register('email' as Path<T>)}
          />
        </FormField>
      </div>

      <FormField
        label="Address"
        htmlFor={`${idPrefix}-address`}
        error={errorFor('address')}
      >
        <Textarea
          id={`${idPrefix}-address`}
          rows={2}
          {...register('address' as Path<T>)}
        />
      </FormField>
    </>
  )
}

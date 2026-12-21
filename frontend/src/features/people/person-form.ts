import { z } from 'zod'

import type { components } from '@/api/schema'

type Person = components['schemas']['PersonResponse']

export const personSchema = z.object({
  first_name: z
    .string()
    .trim()
    .min(1, 'Enter a first name.')
    .max(100, 'Use 100 characters or fewer.'),
  middle_name: z.string().trim().max(100, 'Use 100 characters or fewer.'),
  last_name: z
    .string()
    .trim()
    .min(1, 'Enter a last name.')
    .max(100, 'Use 100 characters or fewer.'),
  date_of_birth: z.string(),
  gender: z.string().trim().max(30, 'Use 30 characters or fewer.'),
  phone: z.string().trim().max(30, 'Use 30 characters or fewer.'),
  email: z
    .string()
    .trim()
    .max(255, 'Use 255 characters or fewer.')
    .refine(
      (value) => value === '' || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value),
      'Enter a valid email address.',
    ),
  address: z.string().trim().max(500, 'Use 500 characters or fewer.'),
})

export type PersonValues = z.infer<typeof personSchema>

export function emptyPersonValues(): PersonValues {
  return {
    first_name: '',
    middle_name: '',
    last_name: '',
    date_of_birth: '',
    gender: '',
    phone: '',
    email: '',
    address: '',
  }
}

export function personValuesFrom(person?: Person): PersonValues {
  if (!person) {
    return emptyPersonValues()
  }
  return {
    first_name: person.first_name,
    middle_name: person.middle_name ?? '',
    last_name: person.last_name,
    date_of_birth: person.date_of_birth ?? '',
    gender: person.gender ?? '',
    phone: person.phone ?? '',
    email: person.email ?? '',
    address: person.address ?? '',
  }
}

export function personBody(values: PersonValues) {
  return {
    first_name: values.first_name,
    middle_name: values.middle_name || null,
    last_name: values.last_name,
    date_of_birth: values.date_of_birth || null,
    gender: values.gender || null,
    phone: values.phone || null,
    email: values.email || null,
    address: values.address || null,
  }
}

export function personName(
  person?: Person | null,
  fallback = 'Unnamed person',
): string {
  if (!person) {
    return fallback
  }
  const name = [person.first_name, person.middle_name, person.last_name]
    .filter(Boolean)
    .join(' ')
  return name || fallback
}

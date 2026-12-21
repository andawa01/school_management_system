import { z } from 'zod'

export const requiredPositiveInt = z
  .string()
  .trim()
  .min(1, 'Enter a whole number.')
  .refine(
    (value) => /^\d+$/.test(value) && Number(value) >= 1,
    'Use a whole number of 1 or more.',
  )

export const optionalPositiveInt = z
  .string()
  .trim()
  .refine(
    (value) => value === '' || (/^\d+$/.test(value) && Number(value) >= 1),
    'Use a whole number of 1 or more.',
  )

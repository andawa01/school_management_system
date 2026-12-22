import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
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
  useClassSectionNames,
  useClassSections,
  useSubjectsList,
} from '@/features/enrollment/lookups'
import { formatDate, todayIsoDate } from '@/lib/format'

import { useGradingScales, useYearTerms } from './assessment-lookups'
import {
  ASSESSMENT_OPERATIONAL_STATUS_VALUES,
  ASSESSMENT_TYPE_VALUES,
  formatAssessmentType,
} from './assessment-rules'

type AcademicYear = components['schemas']['AcademicYearResponse']
type Assessment = components['schemas']['AssessmentResponse']

const WHOLE_NUMBER = /^\d+$/

const assessmentSchema = z.object({
  title: z
    .string()
    .trim()
    .min(1, 'Enter a title.')
    .max(200, 'Use 200 characters or fewer.'),
  assessment_type: z.enum(ASSESSMENT_TYPE_VALUES),
  academic_term_id: z.string().min(1, 'Choose an academic term.'),
  class_section_id: z.string().min(1, 'Choose a class section.'),
  subject_id: z.string().min(1, 'Choose a subject.'),
  grading_scale_id: z.string().min(1, 'Choose a grading scale.'),
  assessment_date: z.string().min(1, 'Choose an assessment date.'),
  maximum_marks: z
    .string()
    .trim()
    .regex(WHOLE_NUMBER, 'Use a whole number.')
    .refine((value) => Number(value) > 0, 'Maximum marks must be greater than zero.'),
  weight_percentage: z
    .string()
    .trim()
    .refine(
      (value) =>
        value === '' ||
        (WHOLE_NUMBER.test(value) && Number(value) >= 1 && Number(value) <= 100),
      'Use a whole number from 1 to 100.',
    ),
  operational_status: z.enum(ASSESSMENT_OPERATIONAL_STATUS_VALUES),
})

type AssessmentValues = z.infer<typeof assessmentSchema>

export function AssessmentFormDialog({
  year,
  assessment,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  assessment?: Assessment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const isEdit = Boolean(assessment)

  const termsQuery = useYearTerms(year.id)
  const sectionsQuery = useClassSections()
  const subjectsQuery = useSubjectsList()
  const scalesQuery = useGradingScales()
  const { names: sectionNames } = useClassSectionNames()

  const terms = (termsQuery.data ?? []).filter(
    (term) => term.status !== 'CLOSED' || term.id === assessment?.academic_term_id,
  )
  const sections = (sectionsQuery.data ?? []).filter(
    (section) => section.is_active || section.id === assessment?.class_section_id,
  )
  const subjects = (subjectsQuery.data ?? []).filter(
    (subject) => subject.is_active || subject.id === assessment?.subject_id,
  )
  const scales = (scalesQuery.data ?? []).filter(
    (scale) => scale.status === 'ACTIVE' || scale.id === assessment?.grading_scale_id,
  )

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AssessmentValues>({
    resolver: zodResolver(assessmentSchema),
    defaultValues: assessment
      ? {
          title: assessment.title,
          assessment_type:
            assessment.assessment_type as AssessmentValues['assessment_type'],
          academic_term_id: assessment.academic_term_id,
          class_section_id: assessment.class_section_id,
          subject_id: assessment.subject_id,
          grading_scale_id: assessment.grading_scale_id,
          assessment_date: assessment.assessment_date,
          maximum_marks: String(assessment.maximum_marks),
          weight_percentage:
            assessment.weight_percentage === null
              ? ''
              : String(assessment.weight_percentage),
          operational_status:
            assessment.operational_status as AssessmentValues['operational_status'],
        }
      : {
          title: '',
          assessment_type: 'CAT',
          academic_term_id: '',
          class_section_id: '',
          subject_id: '',
          grading_scale_id: '',
          assessment_date: todayIsoDate(),
          maximum_marks: '100',
          weight_percentage: '',
          operational_status: 'OPEN',
        },
  })

  const mutation = useMutation({
    mutationFn: async (values: AssessmentValues) => {
      const body = {
        title: values.title,
        assessment_type: values.assessment_type,
        assessment_date: values.assessment_date,
        maximum_marks: Number(values.maximum_marks),
        weight_percentage:
          values.weight_percentage === '' ? null : Number(values.weight_percentage),
        grading_scale_id: values.grading_scale_id,
        operational_status: values.operational_status,
      }
      if (assessment) {
        const { data } = await api.PATCH('/api/v1/assessments/{assessment_id}', {
          params: { path: { assessment_id: assessment.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/assessments', {
        body: {
          ...body,
          academic_term_id: values.academic_term_id,
          class_section_id: values.class_section_id,
          subject_id: values.subject_id,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data) => {
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      toast.success(isEdit ? 'Assessment updated.' : 'Assessment created.')
      onOpenChange(false)
      if (!assessment) {
        navigate(`/app/assessments/${data.id}`)
      }
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const termLabel = assessment
    ? (termsQuery.data ?? []).find((term) => term.id === assessment.academic_term_id)
    : undefined
  const subjectLabel = assessment
    ? (subjectsQuery.data ?? []).find((subject) => subject.id === assessment.subject_id)
    : undefined

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{isEdit ? 'Edit assessment' : 'New assessment'}</DialogTitle>
          <DialogDescription>
            {isEdit
              ? 'Change the assessment details. Class, subject and term cannot change after creation.'
              : `Create an assessment for ${year.name}. You can only create assessments for the classes and subjects you teach.`}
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
            label="Title"
            htmlFor="assessment-title"
            error={errors.title?.message}
            required
          >
            <Input
              id="assessment-title"
              autoFocus
              maxLength={200}
              {...register('title')}
            />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Assessment type"
              htmlFor="assessment-type"
              error={errors.assessment_type?.message}
              required
            >
              <Select id="assessment-type" {...register('assessment_type')}>
                {ASSESSMENT_TYPE_VALUES.map((type) => (
                  <option key={type} value={type}>
                    {formatAssessmentType(type)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField
              label="Assessment date"
              htmlFor="assessment-date"
              error={errors.assessment_date?.message}
              hint={`The date must fall inside the chosen term and ${year.name} (${formatDate(year.start_date)} to ${formatDate(year.end_date)}).`}
              required
            >
              <Input
                id="assessment-date"
                type="date"
                {...register('assessment_date')}
              />
            </FormField>
          </div>

          {isEdit && assessment ? (
            <div className="rounded-md border p-3 text-sm">
              <p>
                <span className="text-muted-foreground">Term:</span>{' '}
                {termLabel
                  ? `Term ${termLabel.term_number} · ${termLabel.name}`
                  : 'Academic term'}
                {' · '}
                <span className="text-muted-foreground">Class:</span>{' '}
                {sectionNames.get(assessment.class_section_id) ?? 'Class section'}
                {' · '}
                <span className="text-muted-foreground">Subject:</span>{' '}
                {subjectLabel
                  ? `${subjectLabel.code} · ${subjectLabel.name}`
                  : 'Subject'}
              </p>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Academic term"
                htmlFor="assessment-term"
                error={errors.academic_term_id?.message}
                required
              >
                <Select id="assessment-term" {...register('academic_term_id')}>
                  <option value="">
                    {termsQuery.isLoading ? 'Loading terms...' : 'Choose a term'}
                  </option>
                  {terms.map((term) => (
                    <option key={term.id} value={term.id}>
                      Term {term.term_number} · {term.name}
                    </option>
                  ))}
                </Select>
              </FormField>
              <FormField
                label="Class section"
                htmlFor="assessment-class"
                error={errors.class_section_id?.message}
                required
              >
                <Select id="assessment-class" {...register('class_section_id')}>
                  <option value="">
                    {sectionsQuery.isLoading ? 'Loading classes...' : 'Choose a class'}
                  </option>
                  {sections.map((section) => (
                    <option key={section.id} value={section.id}>
                      {sectionNames.get(section.id) ?? section.name}
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>
          )}

          {!isEdit ? (
            <FormField
              label="Subject"
              htmlFor="assessment-subject"
              error={errors.subject_id?.message}
              required
            >
              <Select id="assessment-subject" {...register('subject_id')}>
                <option value="">
                  {subjectsQuery.isLoading ? 'Loading subjects...' : 'Choose a subject'}
                </option>
                {subjects.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.code} · {subject.name}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          <FormField
            label="Grading scale"
            htmlFor="assessment-scale"
            error={errors.grading_scale_id?.message}
            hint={
              !isEdit && !scalesQuery.isLoading && scales.length === 0
                ? 'No active grading scale is available. Create and activate one in the Grading scales tab.'
                : 'Only active grading scales with grade ranges can be used.'
            }
            required
          >
            <Select id="assessment-scale" {...register('grading_scale_id')}>
              <option value="">
                {scalesQuery.isLoading ? 'Loading grading scales...' : 'Choose a scale'}
              </option>
              {scales.map((scale) => (
                <option key={scale.id} value={scale.id}>
                  {scale.name} (v{scale.version})
                </option>
              ))}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-3">
            <FormField
              label="Maximum marks"
              htmlFor="assessment-max"
              error={errors.maximum_marks?.message}
              required
            >
              <Input
                id="assessment-max"
                inputMode="numeric"
                {...register('maximum_marks')}
              />
            </FormField>
            <FormField
              label="Weight %"
              htmlFor="assessment-weight"
              error={errors.weight_percentage?.message}
              hint="Optional."
            >
              <Input
                id="assessment-weight"
                inputMode="numeric"
                {...register('weight_percentage')}
              />
            </FormField>
            <FormField
              label="Assessment status"
              htmlFor="assessment-status"
              error={errors.operational_status?.message}
              required
            >
              <Select id="assessment-status" {...register('operational_status')}>
                {ASSESSMENT_OPERATIONAL_STATUS_VALUES.map((status) => (
                  <option key={status} value={status}>
                    {status.charAt(0) + status.slice(1).toLowerCase()}
                  </option>
                ))}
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
              {isEdit ? 'Save changes' : 'Create assessment'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

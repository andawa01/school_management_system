import { useQueries, useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import { useAcademicYears } from '@/features/enrollment/lookups'

type GradingScaleStatus = 'DRAFT' | 'ACTIVE' | 'ARCHIVED'

export function useYearTerms(yearId: string) {
  return useQuery({
    queryKey: ['academics', 'terms', yearId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/academic-years/{year_id}/terms', {
        params: { path: { year_id: yearId } },
      })
      return data ?? []
    },
    enabled: Boolean(yearId),
  })
}

/** All academic years and their terms, to look up a term by id. */
export function useAllTerms() {
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const termQueries = useQueries({
    queries: years.map((year) => ({
      queryKey: ['academics', 'terms', year.id],
      queryFn: async () => {
        const { data } = await api.GET('/api/v1/academic-years/{year_id}/terms', {
          params: { path: { year_id: year.id } },
        })
        return data ?? []
      },
    })),
  })
  const terms = termQueries.flatMap((query) => query.data ?? [])
  const isLoading = yearsQuery.isLoading || termQueries.some((query) => query.isLoading)
  const error =
    yearsQuery.error ?? termQueries.find((query) => query.error)?.error ?? null

  return { years, terms, isLoading, error }
}

export function useGradingScales(
  options: { status?: GradingScaleStatus; enabled?: boolean } = {},
) {
  const { status, enabled = true } = options
  return useQuery({
    queryKey: ['grading-scales', status ?? 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grading-scales', {
        params: { query: { status } },
      })
      return data ?? []
    },
    enabled,
  })
}

export function useGradingScale(scaleId: string, enabled = true) {
  return useQuery({
    queryKey: ['grading-scales', 'one', scaleId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grading-scales/{scale_id}', {
        params: { path: { scale_id: scaleId } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(scaleId) && enabled,
  })
}

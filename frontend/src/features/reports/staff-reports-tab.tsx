import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { formatDate, formatEnumLabel } from '@/lib/format'

import { useStaffReport } from './report-lookups'
import { STAFF_EMPLOYMENT_STATUS_VALUES } from './report-rules'

type StaffReportItem = components['schemas']['StaffReportItem']

export function StaffReportsTab() {
  const departmentsQuery = useQuery({
    queryKey: ['departments'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/departments')
      return data ?? []
    },
  })
  const departments = departmentsQuery.data ?? []

  const [departmentId, setDepartmentId] = useState('')
  const [employmentStatus, setEmploymentStatus] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const reportQuery = useStaffReport({
    departmentId: departmentId || undefined,
    employmentStatus: employmentStatus || undefined,
    search: search || undefined,
    page,
  })
  const report = reportQuery.data
  const pageCount = pageCountOf(report?.total ?? 0)

  const columns: DataTableColumn<StaffReportItem>[] = [
    {
      key: 'employee_number',
      header: 'Employee no.',
      cell: (item) => item.employee_number,
    },
    {
      key: 'full_name',
      header: 'Name',
      cell: (item) => <span className="font-medium">{item.full_name}</span>,
    },
    { key: 'department', header: 'Department', cell: (item) => item.department ?? '—' },
    { key: 'job_title', header: 'Job title', cell: (item) => item.job_title },
    {
      key: 'employment_type',
      header: 'Type',
      cell: (item) => formatEnumLabel(item.employment_type),
    },
    {
      key: 'employment_status',
      header: 'Status',
      cell: (item) => formatEnumLabel(item.employment_status),
    },
    { key: 'hire_date', header: 'Hired', cell: (item) => formatDate(item.hire_date) },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Staff report</CardTitle>
        <CardDescription>
          Staff members with employment status and department.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            setSearch(searchInput.trim())
            setPage(1)
          }}
        >
          <div className="space-y-1">
            <label htmlFor="staff-report-department" className="text-sm font-medium">
              Department
            </label>
            <Select
              id="staff-report-department"
              className="lg:w-48"
              value={departmentId}
              onChange={(event) => {
                setDepartmentId(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All departments</option>
              {departments.map((department) => (
                <option key={department.id} value={department.id}>
                  {department.name}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1">
            <label htmlFor="staff-report-status" className="text-sm font-medium">
              Employment status
            </label>
            <Select
              id="staff-report-status"
              className="lg:w-44"
              value={employmentStatus}
              onChange={(event) => {
                setEmploymentStatus(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All</option>
              {STAFF_EMPLOYMENT_STATUS_VALUES.map((item) => (
                <option key={item} value={item}>
                  {formatEnumLabel(item)}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1">
            <label htmlFor="staff-report-search" className="text-sm font-medium">
              Search
            </label>
            <Input
              id="staff-report-search"
              placeholder="Name or employee number"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          </div>

          <Button type="submit" variant="outline">
            Apply
          </Button>
        </form>

        {report ? (
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <p className="text-sm text-muted-foreground">Total staff</p>
              <p className="text-xl font-semibold">{report.summary.total_staff}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Active staff</p>
              <p className="text-xl font-semibold">{report.summary.active_staff}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">By status</p>
              <p className="text-sm">
                {Object.entries(report.summary.by_status)
                  .map(([key, count]) => `${formatEnumLabel(key)}: ${count}`)
                  .join(' · ') || '—'}
              </p>
            </div>
          </div>
        ) : null}

        <DataTable
          columns={columns}
          rows={report?.items ?? []}
          getRowId={(item) => item.staff_id}
          isLoading={reportQuery.isLoading}
          error={reportQuery.error ? getErrorMessage(reportQuery.error) : null}
          emptyMessage="No staff members match the filters."
          caption="Staff report"
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>
    </Card>
  )
}

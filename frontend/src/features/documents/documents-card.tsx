import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, LoaderCircle, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, apiDownload, apiUpload, getErrorMessage } from '@/api/client'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { formatDateTime, formatFileSize } from '@/lib/format'

export interface DocumentItem {
  id: string
  document_type: string
  description: string | null
  stored_file: {
    original_filename: string
    mime_type: string
    file_size: number
    created_at: string
  }
  created_at: string
}

export type DocumentOwner = 'student' | 'staff'

const MAX_FILE_BYTES = 10 * 1024 * 1024

function ownerBasePath(ownerType: DocumentOwner): string {
  return ownerType === 'student' ? '/api/v1/students' : '/api/v1/staff'
}

async function listDocuments(
  ownerType: DocumentOwner,
  ownerId: string,
  search: string,
  page: number,
): Promise<{ items: DocumentItem[]; total: number }> {
  const params = {
    query: { search: search || undefined, page, page_size: PAGE_SIZE },
  }
  if (ownerType === 'student') {
    const { data, response } = await api.GET(
      '/api/v1/students/{student_id}/documents',
      { params: { ...params, path: { student_id: ownerId } } },
    )
    const rows = data ?? []
    return { items: rows, total: totalFromResponse(response, rows) }
  }
  const { data, response } = await api.GET('/api/v1/staff/{staff_id}/documents', {
    params: { ...params, path: { staff_id: ownerId } },
  })
  const rows = data ?? []
  return { items: rows, total: totalFromResponse(response, rows) }
}

const uploadSchema = z.object({
  document_type: z
    .string()
    .trim()
    .min(1, 'Enter a document type.')
    .max(50, 'Use 50 characters or fewer.'),
  description: z.string().trim().max(500, 'Use 500 characters or fewer.'),
})

type UploadValues = z.infer<typeof uploadSchema>

function UploadDocumentDialog({
  ownerType,
  ownerId,
  open,
  onOpenChange,
}: {
  ownerType: DocumentOwner
  ownerId: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<UploadValues>({
    resolver: zodResolver(uploadSchema),
    defaultValues: { document_type: '', description: '' },
  })
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: async (values: UploadValues) => {
      if (!file) {
        throw new Error('Choose a file to upload.')
      }
      const formData = new FormData()
      formData.append('file', file)
      formData.append('document_type', values.document_type)
      if (values.description) {
        formData.append('description', values.description)
      }
      return apiUpload<DocumentItem>(
        `${ownerBasePath(ownerType)}/${ownerId}/documents`,
        formData,
      )
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['documents', ownerType, ownerId],
      })
      toast.success('Document uploaded.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Upload document</DialogTitle>
          <DialogDescription>
            Files are private. Only signed-in users with permission can download them.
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
            label="File"
            htmlFor="document-file"
            error={fileError ?? undefined}
            hint="PDF, JPEG, PNG or DOCX. Up to 10 MB."
            required
          >
            <Input
              id="document-file"
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.docx,application/pdf,image/jpeg,image/png,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={(event) => {
                const selected = event.target.files?.[0] ?? null
                if (selected && selected.size > MAX_FILE_BYTES) {
                  setFile(null)
                  setFileError('The file is too large. The limit is 10 MB.')
                  return
                }
                setFile(selected)
                setFileError(null)
              }}
            />
          </FormField>

          <FormField
            label="Document type"
            htmlFor="document-type"
            error={errors.document_type?.message}
            hint="For example: Birth certificate, ID copy or Transcript."
            required
          >
            <Input
              id="document-type"
              placeholder="Birth certificate"
              {...register('document_type')}
            />
          </FormField>

          <FormField
            label="Description"
            htmlFor="document-description"
            error={errors.description?.message}
            hint="Optional."
          >
            <Textarea id="document-description" rows={2} {...register('description')} />
          </FormField>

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
              Upload
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function DocumentsCard({
  ownerType,
  ownerId,
  canManage,
}: {
  ownerType: DocumentOwner
  ownerId: string
  canManage: boolean
}) {
  const queryClient = useQueryClient()
  const [uploadOpen, setUploadOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<DocumentItem | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const documentsQuery = useQuery({
    queryKey: ['documents', ownerType, ownerId, search, page],
    queryFn: () => listDocuments(ownerType, ownerId, search, page),
    enabled: Boolean(ownerId),
  })
  const documents = documentsQuery.data?.items ?? []
  const pageCount = pageCountOf(documentsQuery.data?.total ?? 0)

  const downloadMutation = useMutation({
    mutationFn: async (document: DocumentItem) => {
      await apiDownload(
        `${ownerBasePath(ownerType)}/${ownerId}/documents/${document.id}/download`,
        document.stored_file.original_filename,
      )
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const deleteMutation = useMutation({
    mutationFn: async (document: DocumentItem) => {
      if (ownerType === 'student') {
        await api.DELETE('/api/v1/students/{student_id}/documents/{document_id}', {
          params: { path: { student_id: ownerId, document_id: document.id } },
        })
        return
      }
      await api.DELETE('/api/v1/staff/{staff_id}/documents/{document_id}', {
        params: { path: { staff_id: ownerId, document_id: document.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['documents', ownerType, ownerId],
      })
      toast.success('Document deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<DocumentItem>[] = [
    {
      key: 'filename',
      header: 'File',
      cell: (document) => (
        <span className="font-medium">{document.stored_file.original_filename}</span>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      cell: (document) => document.document_type,
    },
    {
      key: 'description',
      header: 'Description',
      cell: (document) => document.description ?? '—',
    },
    {
      key: 'size',
      header: 'Size',
      cell: (document) => formatFileSize(document.stored_file.file_size),
    },
    {
      key: 'uploaded',
      header: 'Uploaded',
      cell: (document) => formatDateTime(document.stored_file.created_at),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (document) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-label={`Download ${document.stored_file.original_filename}`}
            disabled={downloadMutation.isPending}
            onClick={() => downloadMutation.mutate(document)}
          >
            {downloadMutation.isPending &&
            downloadMutation.variables?.id === document.id ? (
              <LoaderCircle className="animate-spin" aria-hidden="true" />
            ) : (
              <Download aria-hidden="true" />
            )}
            Download
          </Button>
          {canManage ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Delete ${document.stored_file.original_filename}`}
              onClick={() => {
                setDeleteError(null)
                setDeleteTarget(document)
              }}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Documents</CardTitle>
        <CardDescription>
          Private files for this record. PDF, JPEG, PNG or DOCX, up to 10 MB each.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setUploadOpen(true)}>
              <Plus aria-hidden="true" />
              Upload document
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by title or type"
          ariaLabel="Search documents"
        />
        <DataTable
          columns={columns}
          rows={documents}
          getRowId={(document) => document.id}
          isLoading={documentsQuery.isLoading}
          error={documentsQuery.error ? getErrorMessage(documentsQuery.error) : null}
          emptyMessage="No documents uploaded yet."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {uploadOpen ? (
        <UploadDocumentDialog
          ownerType={ownerType}
          ownerId={ownerId}
          open
          onOpenChange={(open) => {
            if (!open) {
              setUploadOpen(false)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setDeleteTarget(null)
            setDeleteError(null)
          }
        }}
        title="Delete document"
        description={
          deleteTarget
            ? `Delete "${deleteTarget.stored_file.original_filename}"? This cannot be undone.`
            : ''
        }
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </Card>
  )
}

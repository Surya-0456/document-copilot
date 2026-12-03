import { useState } from 'react'
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Button } from '@/components/ui/button'
import { useCollections } from '@/hooks/useCollections'
import { api, type ProcessingStatus } from '@/lib/api'
import { getFriendlyErrorMessage } from '@/lib/errors'

interface UploadDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** If set, the dialog skips collection-picking and uploads straight
   * into this collection (the "navigate into a collection, then add
   * files" flow). If null, the user picks or creates one first. */
  preselectedCollectionId: number | null
  onUploadsSettled?: () => void
}

type FileState = {
  file: File
  uploadPercent: number
  status: 'uploading' | 'uploaded' | ProcessingStatus | 'error'
  documentId: number | null
  errorMessage: string | null
}

const ACCEPTED_EXTENSIONS = ['.pdf', '.txt', '.md', '.docx']

function statusLabel(status: FileState['status']): string {
  switch (status) {
    case 'uploading': return 'Uploading…'
    case 'uploaded': return 'Uploaded — starting…'
    case 'parsing': return 'Reading…'
    case 'chunking': return 'Organizing…'
    case 'embedding': return 'Understanding…'
    case 'ready': return 'Ready'
    case 'failed': return 'Failed'
    case 'error': return 'Upload failed'
    default: return status
  }
}

export function UploadDialog({
  open,
  onOpenChange,
  preselectedCollectionId,
  onUploadsSettled,
}: UploadDialogProps) {
  const { collections, createCollection } = useCollections()
  const [selectedCollectionId, setSelectedCollectionId] = useState<number | null>(
    preselectedCollectionId,
  )
  const [fileStates, setFileStates] = useState<FileState[]>([])
  const [isUploading, setIsUploading] = useState(false)

  function handleFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files ?? [])
    setFileStates(
      picked.map((file) => ({
        file,
        uploadPercent: 0,
        status: 'uploading',
        documentId: null,
        errorMessage: null,
      })),
    )
  }

  function pollUntilSettled(index: number, documentId: number) {
    const interval = setInterval(async () => {
      try {
        const doc = await api.getDocument(documentId)
        setFileStates((prev) => {
          const next = [...prev]
          next[index] = { ...next[index], status: doc.processing_status, errorMessage: doc.processing_error }
          return next
        })
        if (doc.processing_status === 'ready' || doc.processing_status === 'failed') {
          clearInterval(interval)
          onUploadsSettled?.()
        }
      } catch {
        clearInterval(interval)
      }
    }, 2000)
  }

  async function handleStartUpload() {
    let collectionId = selectedCollectionId
    if (collectionId === null) {
      const created = await createCollection()
      if (!created) return
      collectionId = created.id
    }

    setIsUploading(true)

    // Uploaded one at a time, in the order the person picked them — matches
    // the "upload what you want to research first" idea: earlier files
    // start processing (and become searchable) sooner, not all at once
    // competing for the same background-task throughput.
    for (let i = 0; i < fileStates.length; i++) {
      try {
        const result = await api.uploadDocument(collectionId, fileStates[i].file, (percent) => {
          setFileStates((prev) => {
            const next = [...prev]
            next[i] = { ...next[i], uploadPercent: percent }
            return next
          })
        })
        setFileStates((prev) => {
          const next = [...prev]
          next[i] = { ...next[i], status: 'uploaded', documentId: result.id, uploadPercent: 100 }
          return next
        })
        pollUntilSettled(i, result.id)
      } catch (err) {
        setFileStates((prev) => {
          const next = [...prev]
          next[i] = { ...next[i], status: 'error', errorMessage: getFriendlyErrorMessage(err) }
          return next
        })
      }
    }

    setIsUploading(false)
  }

  function handleClose(nextOpen: boolean) {
    if (!nextOpen) {
      setFileStates([])
      setSelectedCollectionId(preselectedCollectionId)
    }
    onOpenChange(nextOpen)
  }

  const allSettled =
    fileStates.length > 0 &&
    fileStates.every((f) => f.status === 'ready' || f.status === 'failed' || f.status === 'error')

  return (
    <Sheet open={open} onOpenChange={handleClose}>
      <SheetContent side="right" className="flex w-full flex-col gap-4 sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Upload documents to research</SheetTitle>
        </SheetHeader>

        {fileStates.length === 0 && (
          <>
            <p className="text-sm text-muted-foreground">
              Upload the files you want to research first — earlier files start being ready to
              chat about sooner, so you can begin while the rest are still being read.
            </p>

            {preselectedCollectionId === null && (
              <div className="flex flex-col gap-2">
                <label className="text-xs font-medium text-muted-foreground">
                  Add to collection
                </label>
                <select
                  className="rounded-md border bg-background px-3 py-2 text-sm"
                  value={selectedCollectionId ?? ''}
                  onChange={(e) => setSelectedCollectionId(e.target.value ? Number(e.target.value) : null)}
                >
                  <option value="" disabled hidden>
                    Select a collection or create one
                  </option>
                  <option value="" style={{ color: '#9ca3af' }}>
                    + Create a new collection
                  </option>
                  {collections.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name ?? 'Untitled collection'}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <input
              type="file"
              multiple
              accept={ACCEPTED_EXTENSIONS.join(',')}
              onChange={handleFilePick}
              className="text-sm"
            />
            <p className="text-xs text-muted-foreground">Supported: PDF, TXT, MD, DOCX</p>
          </>
        )}

        {fileStates.length > 0 && (
          <div className="flex flex-1 flex-col gap-3 overflow-y-auto">
            {fileStates.map((fs, i) => (
              <div key={i} className="flex flex-col gap-1 rounded-lg border p-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="truncate font-medium">{fs.file.name}</span>
                  <span
                    className={`shrink-0 text-xs ${
                      fs.status === 'ready'
                        ? 'text-green-700'
                        : fs.status === 'failed' || fs.status === 'error'
                          ? 'text-red-700'
                          : 'text-muted-foreground'
                    }`}
                  >
                    {statusLabel(fs.status)}
                  </span>
                </div>
                {fs.status === 'uploading' && (
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full bg-foreground transition-all"
                      style={{ width: `${fs.uploadPercent}%` }}
                    />
                  </div>
                )}
                {fs.errorMessage && <p className="text-xs text-red-700">{fs.errorMessage}</p>}
              </div>
            ))}
          </div>
        )}

        {fileStates.length === 0 ? (
          <Button disabled>Choose files above to begin</Button>
        ) : allSettled ? (
          <Button onClick={() => handleClose(false)}>Done</Button>
        ) : (
          <Button onClick={handleStartUpload} disabled={isUploading}>
            {isUploading ? 'Uploading…' : 'Start upload'}
          </Button>
        )}
      </SheetContent>
    </Sheet>
  )
}
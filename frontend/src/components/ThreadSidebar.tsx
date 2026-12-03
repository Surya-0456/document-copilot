import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useThreads } from '@/hooks/useThreads'
import { useCollections } from '@/hooks/useCollections'
import { useDocuments } from '@/hooks/useDocuments'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/Skeleton'
import { NewChatDialog } from '@/components/NewChatDialog'
import { UploadDialog } from '@/components/UploadDialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { ChevronRight, ChevronDown, MoreVertical, Pencil, Trash2, FileText, X } from 'lucide-react'
import type { ProcessingStatus, Collection } from '@/lib/api'

function StatusBadge({ status }: { status: ProcessingStatus }) {
  const label =
    status === 'ready' ? 'Ready'
    : status === 'failed' ? 'Failed'
    : 'Processing…'
  const color =
    status === 'ready' ? 'bg-green-100 text-green-800'
    : status === 'failed' ? 'bg-red-100 text-red-800'
    : 'bg-amber-100 text-amber-800'
  return <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium ${color}`}>{label}</span>
}

function CollectionNode({
  collection,
  onDeleteCollection,
}: {
  collection: Collection
  onDeleteCollection: (collectionId: number) => void
}) {
  const [isExpanded, setIsExpanded] = useState(false)
  const [isUploadOpen, setIsUploadOpen] = useState(false)
  const { documents, deleteDocument } = useDocuments(collection.id)
  const { threads } = useThreads()
  const { threadId: activeThreadId } = useParams<{ threadId: string }>()
  const collectionThreads = threads.filter((t) => t.collection_ids.includes(collection.id))

  function handleDeleteFile(docId: number, status: ProcessingStatus, filename: string | null) {
    if (status === 'ready') {
      const confirmed = window.confirm(
        `Delete "${filename ?? 'this file'}"? Any chats researching this collection will lose access to it. This cannot be undone.`,
      )
      if (!confirmed) return
    }
    deleteDocument(docId)
  }

  return (
    <li className="flex flex-col">
      <div className="group flex items-center gap-1">
        <button
          type="button"
          onClick={() => setIsExpanded((v) => !v)}
          className="flex flex-1 items-center gap-1.5 rounded-md px-2 py-1.5 text-left text-sm font-medium hover:bg-muted/50"
        >
          {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          <span className="truncate">{collection.name ?? 'Naming…'}</span>
        </button>
        <button
          type="button"
          onClick={() => onDeleteCollection(collection.id)}
          className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-muted-foreground opacity-0 hover:bg-muted hover:text-destructive group-hover:opacity-100"
          title="Delete collection"
        >
          <Trash2 size={13} />
        </button>
      </div>

      {isExpanded && (
        <div className="ml-5 flex flex-col gap-2 border-l pl-3 pt-1">
          {documents.length > 0 && (
            <div className="flex flex-col gap-1">
              {documents.map((doc) => (
                <div key={doc.id} className="group/file flex items-center gap-1.5 text-xs text-muted-foreground">
                  <FileText size={12} className="shrink-0" />
                  <span className="truncate">{doc.filename ?? 'Untitled file'}</span>
                  <StatusBadge status={doc.processing_status} />
                  <button
                    type="button"
                    onClick={() => handleDeleteFile(doc.id, doc.processing_status, doc.filename)}
                    className="shrink-0 opacity-0 hover:text-destructive group-hover/file:opacity-100"
                    title="Delete this file"
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {collectionThreads.length > 0 && (
            <ul className="flex flex-col gap-1">
              {collectionThreads.map((thread) => (
                <li key={thread.id}>
                  <Link
                    to={`/chat/${thread.id}`}
                    className={`block truncate rounded px-1.5 py-1 text-xs ${
                      String(thread.id) === activeThreadId ? 'bg-muted font-medium' : 'hover:bg-muted/50'
                    }`}
                  >
                    {thread.title ?? 'New Chat'}
                  </Link>
                </li>
              ))}
            </ul>
          )}

          {documents.length === 0 && collectionThreads.length === 0 && (
            <p className="text-xs text-muted-foreground">Empty</p>
          )}
          <button
            type="button"
            onClick={() => setIsUploadOpen(true)}
            className="self-start text-xs text-muted-foreground underline hover:text-foreground"
          >
            + Add files
          </button>
          <UploadDialog
            open={isUploadOpen}
            onOpenChange={setIsUploadOpen}
            preselectedCollectionId={collection.id}
          />
        </div>
      )}
    </li>
  )
}

export function ThreadSidebar() {
  const navigate = useNavigate()
  const { threadId: activeThreadId } = useParams<{ threadId: string }>()
  const { threads, isLoading, error, isCreating, createThread, renameThread, deleteThread } =
    useThreads()
  const { collections, isLoading: collectionsLoading, deleteCollection } = useCollections()
  const [renamingId, setRenamingId] = useState<number | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [isNewChatOpen, setIsNewChatOpen] = useState(false)
  const [isUploadOpen, setIsUploadOpen] = useState(false)

  async function handleCreateThread(collectionIds: number[]) {
    const thread = await createThread(collectionIds)
    if (thread) {
      setIsNewChatOpen(false)
      navigate(`/chat/${thread.id}`)
    }
  }

  function startRename(threadId: number, currentTitle: string | null) {
    setRenamingId(threadId)
    setRenameValue(currentTitle ?? 'New Chat')
  }

  async function confirmRename(threadId: number) {
    const trimmed = renameValue.trim()
    if (trimmed) await renameThread(threadId, trimmed)
    setRenamingId(null)
  }

  async function handleDelete(threadId: number) {
    const confirmed = window.confirm('Delete this chat and all its messages? This cannot be undone.')
    if (!confirmed) return

    const wasActive = String(threadId) === activeThreadId
    const deleted = await deleteThread(threadId)
    if (deleted && wasActive) navigate('/chat')
  }

  async function handleDeleteCollection(collectionId: number) {
    const confirmed = window.confirm(
      'Delete this collection and all files in it? Chats that researched it will lose access to those files. This cannot be undone.',
    )
    if (!confirmed) return
    await deleteCollection(collectionId)
  }

  const unlinkedThreads = threads.filter((t) => t.collection_ids.length === 0)

  return (
    <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
      <Button onClick={() => setIsNewChatOpen(true)} disabled={isCreating} size="sm">
        {isCreating ? 'Creating…' : 'New Chat'}
      </Button>

      <NewChatDialog
        open={isNewChatOpen}
        onOpenChange={setIsNewChatOpen}
        onConfirm={handleCreateThread}
        isCreating={isCreating}
      />
      <Button onClick={() => setIsUploadOpen(true)} disabled={isCreating} size="sm" variant="outline">
        Upload documents
      </Button>

      <UploadDialog
        open={isUploadOpen}
        onOpenChange={setIsUploadOpen}
        preselectedCollectionId={null}
      />

      {(isLoading || collectionsLoading) && (
        <div className="flex flex-col gap-2">
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      )}

      {error && <p className="text-sm text-destructive">{error}</p>}

      {!collectionsLoading && collections.length === 0 && (
        <p className="text-sm text-muted-foreground">No collections yet.</p>
      )}

      <ul className="flex flex-col gap-1">
        {collections.map((collection) => (
          <CollectionNode
            key={collection.id}
            collection={collection}
            onDeleteCollection={handleDeleteCollection}
          />
        ))}
      </ul>

      {unlinkedThreads.length > 0 && (
        <>
          <p className="mt-2 text-xs font-medium text-muted-foreground">Other chats</p>
          <ul className="flex flex-col gap-2">
            {unlinkedThreads.map((thread) => {
              const isActive = String(thread.id) === activeThreadId
              const isRenaming = renamingId === thread.id

              return (
                <li
                  key={thread.id}
                  className={`group flex items-center gap-1 rounded-lg border px-3 py-2 ${
                    isActive ? 'border-foreground/30 bg-muted' : 'border-transparent hover:bg-muted/50'
                  }`}
                >
                  {isRenaming ? (
                    <Input
                      autoFocus
                      value={renameValue}
                      onChange={(e) => setRenameValue(e.target.value)}
                      onBlur={() => confirmRename(thread.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') confirmRename(thread.id)
                        if (e.key === 'Escape') setRenamingId(null)
                      }}
                      className="h-7 flex-1 text-sm"
                    />
                  ) : (
                    <Link to={`/chat/${thread.id}`} className="flex-1 truncate text-sm font-medium">
                      {thread.title ?? 'New Chat'}
                    </Link>
                  )}

                  {!isRenaming && (
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md opacity-0 hover:bg-muted group-hover:opacity-100"
                        aria-label="Chat options"
                      >
                        <MoreVertical size={14} />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem onClick={() => startRename(thread.id, thread.title)}>
                          <Pencil size={14} className="mr-2" />
                          Rename
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          onClick={() => handleDelete(thread.id)}
                          className="text-destructive"
                        >
                          <Trash2 size={14} className="mr-2" />
                          Delete
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  )}
                </li>
              )
            })}
          </ul>
        </>
      )}
    </div>
  )
}
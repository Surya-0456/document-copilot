import { Link, useNavigate, useParams } from 'react-router-dom'
import { useThreads } from '@/hooks/useThreads'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/Skeleton'

export function ThreadSidebar() {
  const navigate = useNavigate()
  const { threadId: activeThreadId } = useParams<{ threadId: string }>()
  const { threads, isLoading, error, isCreating, createThread } = useThreads()

  async function handleNewThread() {
    const thread = await createThread()
    if (thread) navigate(`/chat/${thread.id}`)
  }

  return (
    <aside className="flex w-64 shrink-0 flex-col gap-3 border-r p-4">
      <Button onClick={handleNewThread} disabled={isCreating} size="sm">
        {isCreating ? 'Creating…' : 'New thread'}
      </Button>

      {isLoading && (
        <div className="flex flex-col gap-2">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      )}

      {error && <p className="text-sm text-destructive">{error}</p>}

      {!isLoading && !error && threads.length === 0 && (
        <p className="text-sm text-muted-foreground">No threads yet.</p>
      )}

      <ul className="flex flex-col gap-1 overflow-y-auto">
        {threads.map((thread) => {
          const isActive = String(thread.id) === activeThreadId
          return (
            <li key={thread.id}>
              <Link
                to={`/chat/${thread.id}`}
                className={`block truncate rounded-md px-3 py-2 text-sm ${
                  isActive ? 'bg-muted font-medium' : 'hover:bg-muted/50'
                }`}
              >
                {thread.title ?? `Thread ${thread.id}`}
              </Link>
            </li>
          )
        })}
      </ul>
    </aside>
  )
}
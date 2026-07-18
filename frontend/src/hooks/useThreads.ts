import { useEffect, useState } from 'react'
import { api, type Thread } from '@/lib/api'
import { getFriendlyErrorMessage } from '@/lib/errors'

/**
 * Shared thread list/create logic — used by both ThreadSidebar (persistent,
 * always visible) and ChatListPage (the empty-state welcome screen), so
 * the two don't duplicate fetch/error-handling logic and can't drift apart.
 */
export function useThreads() {
  const [threads, setThreads] = useState<Thread[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)

  useEffect(() => {
    api
      .listThreads()
      .then(setThreads)
      .catch((err) => setError(getFriendlyErrorMessage(err)))
      .finally(() => setIsLoading(false))
  }, [])

  async function createThread(): Promise<Thread | null> {
    setIsCreating(true)
    try {
      const thread = await api.createThread()
      setThreads((prev) => [thread, ...prev])
      return thread
    } catch (err) {
      setError(getFriendlyErrorMessage(err))
      return null
    } finally {
      setIsCreating(false)
    }
  }

  return { threads, isLoading, error, isCreating, createThread }
}
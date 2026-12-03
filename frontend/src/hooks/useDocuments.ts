import { useEffect, useState } from 'react'
import { api, type DocumentSummary } from '@/lib/api'
import { getFriendlyErrorMessage } from '@/lib/errors'

export function useDocuments(collectionId: number | null) {
  const [documents, setDocuments] = useState<DocumentSummary[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  function refresh() {
    return api
      .listDocuments()
      .then(setDocuments)
      .catch((err) => setError(getFriendlyErrorMessage(err)))
  }

  useEffect(() => {
    setIsLoading(true)
    refresh().finally(() => setIsLoading(false))
  }, [])

  useEffect(() => {
    const stillProcessing = documents.some(
      (d) => d.processing_status !== 'ready' && d.processing_status !== 'failed',
    )
    if (!stillProcessing) return

    const interval = setInterval(() => {
      refresh()
    }, 3000)
    return () => clearInterval(interval)
  }, [documents])

  async function deleteDocument(documentId: number): Promise<boolean> {
    try {
      await api.deleteDocument(documentId)
      setDocuments((prev) => prev.filter((d) => d.id !== documentId))
      return true
    } catch (err) {
      setError(getFriendlyErrorMessage(err))
      return false
    }
  }

  const filtered = collectionId === null ? documents : documents.filter((d) => d.collection_id === collectionId)

  return { documents: filtered, isLoading, error, refresh, deleteDocument }
}
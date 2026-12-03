import { useEffect, useState } from 'react'
import { api, type Collection } from '@/lib/api'
import { getFriendlyErrorMessage } from '@/lib/errors'

export function useCollections() {
  const [collections, setCollections] = useState<Collection[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)

  function refresh() {
    setIsLoading(true)
    return api
      .listCollections()
      .then(setCollections)
      .catch((err) => setError(getFriendlyErrorMessage(err)))
      .finally(() => setIsLoading(false))
  }

  useEffect(() => {
    refresh()
  }, [])

  async function createCollection(): Promise<Collection | null> {
    setIsCreating(true)
    try {
      const collection = await api.createCollection()
      setCollections((prev) => [collection, ...prev])
      return collection
    } catch (err) {
      setError(getFriendlyErrorMessage(err))
      return null
    } finally {
      setIsCreating(false)
    }
  }

  async function renameCollection(collectionId: number, name: string): Promise<boolean> {
    try {
      const updated = await api.renameCollection(collectionId, name)
      setCollections((prev) => prev.map((c) => (c.id === collectionId ? updated : c)))
      return true
    } catch (err) {
      setError(getFriendlyErrorMessage(err))
      return false
    }
  }

  async function deleteCollection(collectionId: number): Promise<boolean> {
    try {
      await api.deleteCollection(collectionId)
      setCollections((prev) => prev.filter((c) => c.id !== collectionId))
      return true
    } catch (err) {
      setError(getFriendlyErrorMessage(err))
      return false
    }
  }

  return {
    collections,
    isLoading,
    error,
    isCreating,
    createCollection,
    renameCollection,
    deleteCollection,
    refresh,
  }
}
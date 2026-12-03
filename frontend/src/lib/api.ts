import { http } from '@/lib/http'
import { uploadFileWithProgress } from '@/lib/http'

export interface Thread {
  id: number
  title: string | null
  created_at: string
  collection_ids: number[]
}

export interface Citation {
  chunk_id: number
  original_filename: string | null
  page_start: number | null
  page_end: number | null
  excerpt: string
}

export interface Message {
  id: number
  thread_id: number
  role: string
  content: string
  created_at: string
  citations: Citation[]
}

export interface Note {
  id: number
  title: string | null
  content: string
  created_at: string
  updated_at: string
}

export interface Collection {
  id: number
  name: string | null
  name_is_user_set: boolean
}

export type ProcessingStatus =
  | 'uploaded'
  | 'parsing'
  | 'chunking'
  | 'embedding'
  | 'ready'
  | 'failed'

  export interface DocumentSummary {
    id: number
    filename: string | null
    processing_status: ProcessingStatus
    collection_id: number | null
  }

export interface DocumentDetail extends DocumentSummary {
  processing_error: string | null
}

export const api = {
  listThreads: () => http.get<Thread[]>('/threads'),
  createThread: (collectionIds: number[], title?: string) =>
    http.post<Thread>('/threads', { title, collection_ids: collectionIds }),
  renameThread: (threadId: number, title: string) =>
    http.patch<Thread>(`/threads/${threadId}`, { title }),
  deleteThread: (threadId: number) => http.delete(`/threads/${threadId}`),
  getThreadMessages: (threadId: number) =>
    http.get<Message[]>(`/threads/${threadId}/messages`),

  listNotes: () => http.get<Note[]>('/notes'),
  createNote: (title?: string) => http.post<Note>('/notes', { title }),
  updateNote: (noteId: number, body: { title?: string; content?: string }) =>
    http.patch<Note>(`/notes/${noteId}`, body),
  deleteNote: (noteId: number) => http.delete(`/notes/${noteId}`),

  listCollections: () => http.get<Collection[]>('/collections'),
  createCollection: (name?: string) => http.post<Collection>('/collections', { name }),
  deleteCollection: (collectionId: number) => http.delete(`/collections/${collectionId}`),
  renameCollection: (collectionId: number, name: string) =>
    http.patch<Collection>(`/collections/${collectionId}`, { name }),

  // listDocuments/getDocument intentionally not collection-scoped on the
  // backend yet (GET /documents/ returns ALL of the user's documents
  // across every collection) — filtering by collection_id happens
  // client-side in useDocuments for now. Worth revisiting as a backend
  // query param (?collection_id=) if this ever becomes a real perf issue.
  listDocuments: () => http.get<DocumentSummary[]>('/documents/'),
  getDocument: (documentId: number) => http.get<DocumentDetail>(`/documents/${documentId}`),
  uploadDocument: (collectionId: number, file: File, onProgress: (percent: number) => void) => {
    const formData = new FormData()
    formData.append('collection_id', String(collectionId))
    formData.append('file', file)
    return uploadFileWithProgress('/documents/upload', formData, onProgress) as Promise<{
      id: number
      filename: string
      processing_status: ProcessingStatus
    }> 
  },
  deleteDocument: (documentId: number) => http.delete(`/documents/${documentId}`),
}
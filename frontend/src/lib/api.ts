import { http } from '@/lib/http'

export interface Thread {
  id: number
  title: string | null
  created_at: string
}

export interface Citation {
  chunk_id: number
  ticker: string | null
  company: string | null
  item: string | null
  item_title: string | null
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

export const api = {
  listThreads: () => http.get<Thread[]>('/threads'),
  createThread: (title?: string) => http.post<Thread>('/threads', { title }),
  getThreadMessages: (threadId: number) =>
    http.get<Message[]>(`/threads/${threadId}/messages`),
}
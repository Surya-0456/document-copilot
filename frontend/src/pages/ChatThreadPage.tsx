import { useEffect, useMemo, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useChat } from '@ai-sdk/react'
import { TextStreamChatTransport } from 'ai'
import { supabase } from '@/lib/supabase'
import { env } from '@/lib/env'
import { api, type Message } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { getFriendlyErrorMessage } from '@/lib/errors'
import { Skeleton } from '@/components/Skeleton'
import { ChatBubble } from '@/components/ChatBubble'
import { ArrowDown, Sparkle } from 'lucide-react'
import { usePageTitle } from '@/lib/use-page-title'

function toUIMessage(message: Message) {
  return {
    id: String(message.id),
    role: message.role as 'user' | 'assistant',
    parts: [{ type: 'text' as const, text: message.content }],
  }
}

function ThinkingIndicator({ status }: { status: 'submitted' | 'streaming' }) {
  return (
    <div className="flex items-center gap-2">
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-foreground text-background">
        <Sparkle size={14} className="animate-pulse" />
      </div>
      <span className="text-sm text-muted-foreground">
        {status === 'submitted' ? 'Searching filings…' : 'Writing the answer…'}
      </span>
    </div>
  )
}

// How close to the bottom (in pixels) counts as "already at the bottom" —
// small tolerance so minor sub-pixel scroll positions don't hide the button.
const NEAR_BOTTOM_THRESHOLD = 80

export default function ChatThreadPage() {
  const { threadId } = useParams<{ threadId: string }>()
  const [input, setInput] = useState('')
  const [isLoadingHistory, setIsLoadingHistory] = useState(true)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [citationsByMessageId, setCitationsByMessageId] = useState<Record<string, Message['citations']>>({})
  const [showScrollToBottom, setShowScrollToBottom] = useState(false)
  const [threadTitle, setThreadTitle] = useState<string | null>(null)

  const scrollContainerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const transport = useMemo(
    () =>
      new TextStreamChatTransport({
        api: `${env.apiBaseUrl}/chat/stream`,
        headers: async () => {
          const { data } = await supabase.auth.getSession()
          return {
            Authorization: `Bearer ${data.session?.access_token ?? ''}`,
          }
        },
        prepareSendMessagesRequest: ({ messages: outgoingMessages }) => ({
          body: {
            thread_id: Number(threadId),
            messages: outgoingMessages,
          },
        }),
      }),
    [threadId]
  )

  const { messages, sendMessage, status, error, setMessages } = useChat({ transport })

  useEffect(() => {
    if (!threadId) return

    setIsLoadingHistory(true)
    setHistoryError(null)

    api
      .getThreadMessages(Number(threadId))
      .then((history) => {
        setMessages(history.map(toUIMessage))
        const citationMap: Record<string, Message['citations']> = {}
        for (const message of history) {
          citationMap[String(message.id)] = message.citations
        }
        setCitationsByMessageId(citationMap)
      })
      .catch((err) => {
        setHistoryError(getFriendlyErrorMessage(err))
      })
      .finally(() => setIsLoadingHistory(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [threadId])
  
  useEffect(() => {
    if (!threadId) return
    api
      .listThreads()
      .then((threads) => {
        const match = threads.find((t) => t.id === Number(threadId))
        setThreadTitle(match?.title ?? `Thread ${threadId}`)
      })
      .catch(() => setThreadTitle(`Thread ${threadId}`))
  }, [threadId])
  
  usePageTitle(threadTitle)
  // Scroll to bottom whenever the message list actually changes in size —
  // covers: history just loaded, a new message was sent, or an answer
  // finished streaming in. Instant (not smooth) on the initial history
  // load so opening a thread doesn't visibly animate through everything.
  const previousMessageCount = useRef(0)
  useEffect(() => {
    if (messages.length === 0) return
    const isInitialLoad = previousMessageCount.current === 0
    bottomRef.current?.scrollIntoView({ behavior: isInitialLoad ? 'auto' : 'smooth' })
    previousMessageCount.current = messages.length
  }, [messages.length, isLoadingHistory])

  function handleScroll() {
    const container = scrollContainerRef.current
    if (!container) return
    const distanceFromBottom =
      container.scrollHeight - container.scrollTop - container.clientHeight
    setShowScrollToBottom(distanceFromBottom > NEAR_BOTTOM_THRESHOLD)
  }

  function scrollToBottom() {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    if (status !== 'ready') return
    sendMessage({ text: input })
    setInput('')
  }

  const isBusy = status === 'submitted' || status === 'streaming'

  return (
    <div className="relative flex h-full flex-col">

      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="relative flex-1 overflow-y-auto px-6 py-4"
      >
        {isLoadingHistory && (
          <div className="flex flex-col gap-3">
            <Skeleton className="h-10 w-3/4" />
            <Skeleton className="h-10 w-2/3 self-end" />
            <Skeleton className="h-10 w-3/4" />
          </div>
        )}
        {historyError && <p className="text-destructive">{historyError}</p>}

        <div className="flex flex-col gap-3">
        {messages
          .filter((message) => message.role === 'user' || message.role === 'assistant')
          .map((message) => {
            const citations = citationsByMessageId[message.id] ?? []
            const text = message.parts
              .filter((part) => part.type === 'text')
              .map((part) => part.text)
              .join('')

            return (
              <ChatBubble
              key={message.id}
              role={message.role as 'user' | 'assistant'}
                text={text}
                citations={citations}
              />
            )
          })}

          {!isLoadingHistory && messages.length === 0 && (
            <p className="text-center text-muted-foreground">Ask a question to get started.</p>
          )}

          {isBusy && <ThinkingIndicator status={status as 'submitted' | 'streaming'} />}

          {status === 'error' && (
            <p className="text-destructive">
              {error?.message ?? 'Something went wrong generating a response. Please try again.'}
            </p>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {showScrollToBottom && (
        <button
          type="button"
          onClick={scrollToBottom}
          aria-label="Scroll to bottom"
          className="absolute bottom-24 right-8 flex h-9 w-9 items-center justify-center rounded-full border bg-background shadow-md hover:bg-muted"
        >
          <ArrowDown size={16} />
        </button>
      )}

      <form onSubmit={handleSubmit} className="flex shrink-0 gap-2 border-t p-4">
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={isBusy}
          placeholder={isBusy ? 'Waiting for a response…' : 'Ask a question...'}
        />
        <Button type="submit" disabled={isBusy || !input.trim()}>
          {isBusy ? 'Thinking…' : 'Send'}
        </Button>
      </form>
    </div>
  )
}
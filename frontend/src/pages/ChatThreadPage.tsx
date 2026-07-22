import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useChat } from '@ai-sdk/react'
import { TextStreamChatTransport } from 'ai'
import { supabase } from '@/lib/supabase'
import { env } from '@/lib/env'
import { api, type Message } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { CitationChip } from '@/components/CitationChip'
import { getFriendlyErrorMessage } from '@/lib/errors'
import { Skeleton } from '@/components/Skeleton'
import { MessageContent } from '@/components/MessageContent'

function toUIMessage(message: Message) {
  return {
    id: String(message.id),
    role: message.role as 'user' | 'assistant',
    parts: [{ type: 'text' as const, text: message.content }],
  }
}

function ThinkingIndicator({ status }: { status: 'submitted' | 'streaming' }) {
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground">
      <span className="flex gap-1">
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.3s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground [animation-delay:-0.15s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground" />
      </span>
      <span>
        {status === 'submitted'
          ? 'Searching filings and preparing a grounded answer — this can take up to a minute.'
          : 'Writing the answer…'}
      </span>
    </div>
  )
}

export default function ChatThreadPage() {
  const { threadId } = useParams<{ threadId: string }>()
  const [input, setInput] = useState('')
  const [isLoadingHistory, setIsLoadingHistory] = useState(true)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [citationsByMessageId, setCitationsByMessageId] = useState<Record<string, Message['citations']>>({})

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

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim()) return
    if (status !== 'ready') return // belt-and-suspenders against double-submit
    sendMessage({ text: input })
    setInput('')
  }

  const isBusy = status === 'submitted' || status === 'streaming'

  return (
    <div className="flex flex-col gap-4 p-6">
      <h1 className="text-2xl font-semibold">Thread {threadId}</h1>

      {isLoadingHistory && (
  <div className="flex flex-col gap-3">
    <Skeleton className="h-10 w-3/4" />
    <Skeleton className="h-10 w-2/3 self-end" />
    <Skeleton className="h-10 w-3/4" />
  </div>
)}
      {historyError && <p className="text-destructive">{historyError}</p>}

      <div className="flex flex-col gap-3">
        {messages.map((message) => {
          const citations = citationsByMessageId[message.id] ?? []
          return (
            <div key={message.id} className="text-sm">
              <strong>{message.role}: </strong>
              {message.role === 'assistant' ? (
                message.parts.map((part, i) =>
                  part.type === 'text' ? <MessageContent key={i} text={part.text} /> : null
                )
              ) : (
                message.parts.map((part, i) =>
                  part.type === 'text' ? <span key={i}>{part.text}</span> : null
                )
              )}

              {citations.length > 0 && (
                <div className="mt-1 flex flex-wrap gap-1">
                  {citations.map((citation) => (
                    <CitationChip key={citation.chunk_id} citation={citation} />
                  ))}
                </div>
              )}
            </div>
          )
        })}

        {!isLoadingHistory && messages.length === 0 && (
          <p className="text-muted-foreground text-center">Ask a question to get started.</p>
        )}
        
        {isBusy && <ThinkingIndicator status={status as 'submitted' | 'streaming'} />}

        {status === 'error' && (
          <p className="text-destructive">
            {error?.message ?? 'Something went wrong generating a response. Please try again.'}
          </p>
        )}
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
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
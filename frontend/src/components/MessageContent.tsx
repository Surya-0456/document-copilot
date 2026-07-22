import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export function MessageContent({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-2 text-sm [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_strong]:font-semibold [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:border-muted-foreground/30 [&_th]:px-2 [&_th]:py-1 [&_td]:border [&_td]:border-muted-foreground/30 [&_td]:px-2 [&_td]:py-1 [&_h3]:font-semibold [&_h3]:mt-2">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
    </div>
  )
}
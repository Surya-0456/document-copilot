import type { Citation } from '@/lib/api'

interface CitationFootnoteProps {
  number: number
  citation: Citation
  isActive: boolean
  onOpen: () => void
}

export function CitationFootnote({ number, citation, isActive, onOpen }: CitationFootnoteProps) {
  const label = citation.original_filename ?? `Source ${citation.chunk_id}`

  return (
    <button
      type="button"
      onClick={onOpen}
      className={`flex w-full items-center gap-2 rounded-md px-2 py-1 text-left text-xs hover:bg-foreground/5 ${
        isActive ? 'bg-foreground/5' : ''
      }`}
    >
      <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-foreground text-background text-[0.6rem]">
        {number}
      </span>
      <span className="truncate text-muted-foreground">{label}</span>
    </button>
  )
}
import type { Citation } from '@/lib/api'
import { X, Maximize2, Minimize2 } from 'lucide-react'

interface SourcePanelProps {
  citation: Citation
  isExpanded: boolean
  onToggleExpand: () => void
  onClose: () => void
}

export function SourcePanel({ citation, isExpanded, onToggleExpand, onClose }: SourcePanelProps) {
  return (
    <div
      className={`flex h-full shrink-0 flex-col gap-3 overflow-y-auto border-l bg-background p-4 transition-all ${
        isExpanded ? 'w-full sm:w-[28rem]' : 'w-64'
      }`}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted-foreground">Source</span>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onToggleExpand}
            className="flex h-6 w-6 items-center justify-center rounded-md hover:bg-muted"
            title={isExpanded ? 'Shrink' : 'Expand'}
          >
            {isExpanded ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="flex h-6 w-6 items-center justify-center rounded-md hover:bg-muted"
            title="Close"
          >
            <X size={13} />
          </button>
        </div>
      </div>

      <div className="text-sm font-semibold">{citation.original_filename ?? 'Source document'}</div>

      {(citation.page_start || citation.page_end) && (
        <div className="text-xs text-muted-foreground">
          Page {citation.page_start}
          {citation.page_end && citation.page_end !== citation.page_start ? `–${citation.page_end}` : ''}
        </div>
      )}

      <p className="whitespace-pre-wrap text-sm text-muted-foreground">{citation.excerpt}</p>
    </div>
  )
}
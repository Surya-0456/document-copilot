import { useState } from 'react'
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Button } from '@/components/ui/button'
import { useCollections } from '@/hooks/useCollections'

interface NewChatDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: (collectionIds: number[]) => void
  isCreating: boolean
}

export function NewChatDialog({ open, onOpenChange, onConfirm, isCreating }: NewChatDialogProps) {
  const { collections, isLoading } = useCollections()
  const [selectedIds, setSelectedIds] = useState<number[]>([])

  function toggle(id: number) {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  function handleConfirm() {
    if (selectedIds.length === 0) return
    onConfirm(selectedIds)
    setSelectedIds([])
  }

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="flex w-full flex-col gap-4 sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Start a new chat</SheetTitle>
        </SheetHeader>

        <p className="text-sm text-muted-foreground">
          Choose which collection(s) to research in this chat. Pick more than one to research
          across them together.
        </p>

        {isLoading && <p className="text-sm text-muted-foreground">Loading collections…</p>}

        {!isLoading && collections.length === 0 && (
          <p className="text-sm text-muted-foreground">
            No collections yet — upload some documents first.
          </p>
        )}

        <div className="flex flex-1 flex-col gap-2 overflow-y-auto">
          {collections.map((collection) => {
            const isSelected = selectedIds.includes(collection.id)
            return (
              <button
                key={collection.id}
                type="button"
                onClick={() => toggle(collection.id)}
                className={`flex items-center gap-3 rounded-lg border px-3 py-2 text-left text-sm ${
                  isSelected ? 'border-foreground/40 bg-muted' : 'border-border hover:bg-muted/50'
                }`}
              >
                <input
                  type="checkbox"
                  checked={isSelected}
                  onChange={() => toggle(collection.id)}
                  className="h-4 w-4 shrink-0"
                  onClick={(e) => e.stopPropagation()}
                />
                <span className="truncate font-medium">{collection.name ?? 'Untitled collection'}</span>
              </button>
            )
          })}
        </div>

        <Button onClick={handleConfirm} disabled={selectedIds.length === 0 || isCreating}>
          {isCreating ? 'Starting…' : 'Start chat'}
        </Button>
      </SheetContent>
    </Sheet>
  )
}
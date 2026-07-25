import { useState } from 'react'
import { Outlet, Link, useNavigate } from 'react-router-dom'
import { supabase } from '@/lib/supabase'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { ThreadSidebar } from '@/components/ThreadSidebar'
import { PageTitleContext } from '@/lib/page-title-context'
import { useThreads } from '@/hooks/useThreads'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { PanelLeftClose, PanelLeftOpen, Search } from 'lucide-react'

export default function Layout() {
  const navigate = useNavigate()
  const [isSidebarOpen, setIsSidebarOpen] = useState(true)
  const [pageTitle, setPageTitle] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const { threads } = useThreads()

  const filteredThreads = threads.filter((t) =>
    (t.title ?? `Thread ${t.id}`).toLowerCase().includes(search.toLowerCase())
  )

  async function handleSignOut() {
    await supabase.auth.signOut()
    navigate('/login')
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <header className="flex shrink-0 items-center justify-between border-b px-6 py-2">
        <div className="flex items-center gap-1">
          <Link to="/chat" className="text-xl font-semibold">
            Document Copilot
          </Link>

          <DropdownMenu onOpenChange={(open) => !open && setSearch('')}>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                className="flex h-8 w-8 items-center justify-center rounded-md hover:bg-muted"
                aria-label="Search threads"
              >
                <Search size={16} />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-64">
              <div className="p-2">
                <Input
                  autoFocus
                  placeholder="Search threads..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="h-8 text-sm"
                />
              </div>
              {filteredThreads.length === 0 && (
                <p className="px-3 py-2 text-sm text-muted-foreground">No threads found.</p>
              )}
              {filteredThreads.map((thread) => (
                <DropdownMenuItem key={thread.id} asChild>
                  <Link to={`/chat/${thread.id}`}>{thread.title ?? `Thread ${thread.id}`}</Link>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>

          <Button
            variant="ghost"
            size="icon"
            onClick={() => setIsSidebarOpen((open) => !open)}
            aria-label={isSidebarOpen ? 'Close sidebar' : 'Open sidebar'}
          >
            {isSidebarOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
          </Button>

          {pageTitle && (
            <>
              <span className="text-muted-foreground">/</span>
              <span className="text-[0.92rem] font-medium text-muted-foreground">
                {pageTitle}
              </span>
            </>
          )}
        </div>
        <Button variant="ghost" size="sm" onClick={handleSignOut}>
          Sign out
        </Button>
      </header>
      <div className="flex flex-1 overflow-hidden">
        {isSidebarOpen && <ThreadSidebar />}
        <main className="flex flex-1 flex-col overflow-hidden">
          <PageTitleContext.Provider value={{ setPageTitle }}>
            <Outlet />
          </PageTitleContext.Provider>
        </main>
      </div>
    </div>
  )
}
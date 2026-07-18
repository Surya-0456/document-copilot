import { Outlet, Link, useNavigate } from 'react-router-dom'
import { supabase } from '@/lib/supabase'
import { Button } from '@/components/ui/button'
import { ThreadSidebar } from '@/components/ThreadSidebar'

export default function Layout() {
  const navigate = useNavigate()

  async function handleSignOut() {
    await supabase.auth.signOut()
    navigate('/login')
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between border-b px-6 py-3">
        <Link to="/chat" className="font-semibold">
          Document Copilot
        </Link>
        <Button variant="ghost" size="sm" onClick={handleSignOut}>
          Sign out
        </Button>
      </header>
      <div className="flex flex-1">
        <ThreadSidebar />
        <main className="flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
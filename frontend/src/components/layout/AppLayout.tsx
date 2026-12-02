import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import { DemoBanner } from './DemoBanner'

export function AppLayout() {
  return (
    <div className="flex h-full font-ui text-ink">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <DemoBanner />
        <main className="fx-main min-h-0 flex-1 overflow-auto px-4 pb-8 pt-1 lg:px-7">
          <div className="mx-auto w-full max-w-[1680px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

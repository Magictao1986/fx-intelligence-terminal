import { lazy, Suspense } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'
import { AppLayout } from '@/components/layout/AppLayout'
import { Skeleton } from '@/components/ui/Skeleton'
import { ErrorBoundary } from '@/components/ErrorBoundary'

const Dashboard = lazy(() => import('@/pages/Dashboard'))
const Strength = lazy(() => import('@/pages/Strength'))
const Charts = lazy(() => import('@/pages/Charts'))
const Correlation = lazy(() => import('@/pages/Correlation'))
const Volatility = lazy(() => import('@/pages/Volatility'))
const Macro = lazy(() => import('@/pages/Macro'))
const Watchlist = lazy(() => import('@/pages/Watchlist'))
const Workspace = lazy(() => import('@/pages/Workspace'))
const System = lazy(() => import('@/pages/System'))

function Page({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  // Keyed by path: a failure on one page stays inside that page and clears on navigation.
  return (
    <ErrorBoundary key={location.pathname} title="此页面渲染出错">
      <Suspense fallback={<Skeleton height={400} rows={6} />}>{children}</Suspense>
    </ErrorBoundary>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Page><Dashboard /></Page>} />
        <Route path="/strength" element={<Page><Strength /></Page>} />
        <Route path="/charts" element={<Page><Charts /></Page>} />
        <Route path="/correlation" element={<Page><Correlation /></Page>} />
        <Route path="/volatility" element={<Page><Volatility /></Page>} />
        <Route path="/macro" element={<Page><Macro /></Page>} />
        <Route path="/watchlist" element={<Page><Watchlist /></Page>} />
        <Route path="/workspace" element={<Page><Workspace /></Page>} />
        <Route path="/system" element={<Page><System /></Page>} />
        <Route path="*" element={<Page><Dashboard /></Page>} />
      </Route>
    </Routes>
  )
}

import { Separator } from '@/components/ui/separator'
import { Toaster } from '@/components/ui/toaster'
import { TooltipProvider } from '@/components/ui/tooltip'
import JobQueueSection from '@/pages/home/sections/JobQueueSection'
import type React from 'react'
import { useCallback, useMemo } from 'react'
import { Link, Outlet, useLocation } from 'react-router'
import type { IAppLayoutProps } from './interface'

const AppLayout: React.FC<IAppLayoutProps> = ({ children }) => {
  const location = useLocation()

  const isDetailPage = useMemo(() => location.pathname.startsWith('/sequences/'), [location])

  const sequenceId = useMemo(() =>
    isDetailPage ? location.pathname.split("/").at(-1) : ""
    , [isDetailPage, location.pathname])

  const handleJobFinished = useCallback(() => {
    window.dispatchEvent(new CustomEvent('segmentation-job-finished'))
  }, [])

  return (
    <TooltipProvider>
      <Toaster />
      <div className='min-h-screen flex flex-col'>
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-8">
          <div className="flex items-center gap-3">
            <Separator className="h-4" orientation="vertical" />
            <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm">
              <span className="text-slate-400">Workspace</span>
              <span className="text-slate-300">/</span>
              <Link className="font-medium text-slate-700 hover:text-cyan-700" to="/">Sequences</Link>
              {isDetailPage && (
                <>
                  <span className="text-slate-300">/</span>
                  <span className="font-medium text-slate-700">{sequenceId}</span>
                </>
              )}
            </nav>
          </div>
        </header>
        <div className="flex-1 bg-[#f5f7fb]">
          {children ?? <Outlet />}
        </div>
        <footer className="text-center py-6 text-[10px] text-slate-400 sm:flex-row">
          <span>Panoramic Segmentation <span className="mx-1.5">·</span> KITTI-360 workspace</span>
        </footer>
      </div>
      <JobQueueSection onJobFinished={handleJobFinished} />
    </TooltipProvider>
  )
}

export default AppLayout

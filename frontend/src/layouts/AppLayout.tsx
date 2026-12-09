import type React from 'react'
import { useMemo } from 'react'
import { Link, Outlet, useLocation } from 'react-router'
import { Separator } from '@/components/ui/separator'
import { Toaster } from '@/components/ui/toaster'
import { TooltipProvider } from '@/components/ui/tooltip'
import JobQueueSection from '@/pages/home/sections/JobQueueSection'
import type { IAppLayoutProps } from './interface'
import { JobQueueProvider } from '@/hooks/use-job-queue'

const AppLayout: React.FC<IAppLayoutProps> = ({ children }) => {
  const location = useLocation()

  const isDetailPage = useMemo(
    () => location.pathname.startsWith('/sequences/'),
    [location.pathname],
  )

  const sequenceId = useMemo(
    () => (isDetailPage ? decodeURIComponent(location.pathname.slice('/sequences/'.length)) : ''),
    [isDetailPage, location.pathname],
  )

  return (
    <TooltipProvider>
      <Toaster />
      <JobQueueProvider>
        <div className="flex min-h-screen flex-col">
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
          <footer className="py-6 text-center text-[10px] text-slate-400 sm:flex-row">
            <span>Panoramic Segmentation <span className="mx-1.5">·</span> KITTI-360 workspace</span>
          </footer>
        </div>
        <JobQueueSection />
      </JobQueueProvider>
    </TooltipProvider>
  )
}

export default AppLayout

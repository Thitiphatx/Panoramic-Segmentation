import type React from 'react'
import { useCallback, useMemo, useState, type MouseEvent } from 'react'
import axios from 'axios'
import { Activity, Clock3 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { toast } from '@/lib/toast'
import { jobApi } from '@/services/api'
import { getJobStatusBadgeColor } from '@/utils/formatter'
import { useJobQueue } from '@/hooks/use-job-queue'

const JobQueueSection: React.FC = () => {
  const { jobs, isLoading, isConnected } = useJobQueue()
  const [isActionPending, setIsActionPending] = useState<string | null>(null)
  const [isExpanded, setIsExpanded] = useState(false)

  const activeJobCount = useMemo(
    () => jobs.filter((job) => job.status === 'Running' || job.status === 'Cancelling' || job.status === 'Queued').length,
    [jobs],
  )

  const handleJobCancel = useCallback(async (event: MouseEvent<HTMLButtonElement>) => {
    const jobId = event.currentTarget.dataset.jobId
    if (!jobId) return

    setIsActionPending(jobId)
    try {
      await jobApi.cancel(jobId)
    } catch (error) {
      if (!axios.isAxiosError(error)) {
        toast.error('Could not cancel job', `Job ${jobId} could not be cancelled. Refresh the queue and try again.`)
      }
    } finally {
      setIsActionPending(null)
    }
  }, [])

  return (jobs.length === 0 ? (<></>) :
    <div className="fixed bottom-32 right-3 z-50 flex w-[min(420px,calc(100vw-2.5rem))] flex-col items-end gap-2 sm:bottom-24 sm:right-6">
      {isExpanded && (
        <Card className="w-full overflow-hidden rounded-2xl border border-slate-200 bg-white p-0 shadow-xl" id="job-queue-panel">
          <CardHeader className="flex flex-col justify-between gap-2 border-b border-slate-100 p-5 sm:flex-row sm:items-center sm:px-6">
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-base font-semibold text-slate-800" id="job-queue-heading">Job queue</h2>
                <Badge className="border-0 bg-cyan-50 px-2 py-0.5 text-[11px] font-medium text-cyan-700" variant="outline">
                  {activeJobCount} active
                </Badge>
              </div>
              <p className="mt-1 text-xs text-slate-400">Track database sync and segmentation progress</p>
            </div>
            <div aria-live="polite" className="flex items-center gap-1.5 text-[11px] text-slate-400">
              <span className={`size-1.5 rounded-full ${isLoading ? 'bg-amber-400' : 'bg-cyan-500'}`} />
              {isLoading ? 'Loading jobs' : isConnected ? 'Online' : 'Reconnecting'}
            </div>
          </CardHeader>

          <CardContent className="max-h-[55vh] divide-y divide-slate-100 overflow-y-auto p-0">
            {jobs.map((job) => (
              <article className="flex items-center gap-4 px-5 py-3.5 sm:px-6" key={job.id}>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-xs font-semibold text-slate-700">
                      {job.type === 'storage' ? 'Database sync' : job.sequence_id || 'Segmentation job'}
                    </p>
                    <Badge className={getJobStatusBadgeColor(job.status)} variant="secondary">
                      {job.status}
                    </Badge>
                  </div>

                  {job.status === 'Failed' && job.error && (
                    <p className="mt-1 truncate text-[11px] text-rose-600" title={job.error}>{job.error}</p>
                  )}

                  <p className="mt-2 text-[11px] text-slate-400">
                    {job.status === 'Queued'
                      ? 'Waiting for a worker'
                      : job.type === 'storage'
                        ? 'Updating sequence database from storage'
                        : job.model_id || 'Segmentation'}
                  </p>

                  {job.total > 0 && (
                    <p className="mt-1 text-[10px] tabular-nums text-slate-400">
                      {job.completed.toLocaleString()} / {job.total.toLocaleString()} frames
                    </p>
                  )}

                  {((job.type === 'storage' && (job.current_sequence || job.current_frame)) ||
                    (job.type !== 'storage' && (job.current_camera || job.current_frame))) && (
                    <p className="mt-1 truncate text-[10px] text-slate-400">
                      {job.type === 'storage'
                        ? job.current_sequence
                        : job.current_camera && `Camera ${job.current_camera}`}
                      {job.current_frame ? ` · Frame ${job.current_frame}` : ''}
                    </p>
                  )}

                  <div className="mt-2 flex items-center gap-2">
                    <Progress
                      aria-label={`${job.type === 'storage' ? 'Database sync' : 'Segmentation'} progress`}
                      className="h-1.5 flex-1"
                      value={job.progress}
                    />
                    <span className="w-9 shrink-0 text-right text-[10px] tabular-nums text-slate-500">
                      {Math.round(job.progress)}%
                    </span>
                    {job.status === 'Running' || job.status === 'Queued' ? (
                      <Button
                        className="h-7 cursor-pointer rounded-lg px-2 text-[11px] text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        data-job-id={job.id}
                        disabled={isActionPending === job.id}
                        onClick={handleJobCancel}
                        size="sm"
                        variant="ghost"
                      >
                        {isActionPending === job.id ? 'Cancelling…' : 'Cancel'}
                      </Button>
                    ) : job.status === 'Cancelling' ? (
                      <span className="shrink-0 text-[11px] text-slate-400">Cancelling…</span>
                    ) : null}
                  </div>
                </div>
              </article>
            ))}

            {!isLoading && jobs.length === 0 && (
              <p className="px-5 py-8 text-center text-sm text-slate-500 sm:px-6">No jobs yet.</p>
            )}
            {isLoading && jobs.length === 0 && (
              <p className="px-5 py-8 text-center text-sm text-slate-400 sm:px-6">Loading jobs…</p>
            )}
          </CardContent>

          <CardFooter className="flex items-center justify-between border-t border-slate-100 p-0 px-5 py-3 text-[11px] text-slate-400 sm:px-6">
            <span>{jobs.length} recent jobs</span>
            <span className="flex items-center gap-1.5"><Clock3 className="size-3.5" /> Queue order</span>
          </CardFooter>
        </Card>
      )}
      <Button
        aria-controls="job-queue-panel"
        aria-expanded={isExpanded}
        className="h-12 cursor-pointer gap-2 rounded-full bg-slate-900 px-5 text-sm font-medium text-white shadow-lg hover:bg-slate-700"
        onClick={() => setIsExpanded((expanded) => !expanded)}
      >
        <Activity className="size-4" />
        Jobs <Badge className="border-0 bg-white/15 px-2 text-white" variant="secondary">{activeJobCount}</Badge>
      </Button>
    </div>
  )
}

export default JobQueueSection

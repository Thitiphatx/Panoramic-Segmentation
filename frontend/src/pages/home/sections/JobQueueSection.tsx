import type React from 'react'
import { Activity, Clock3 } from 'lucide-react'
import axios from 'axios'
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { apiClient } from '@/lib/api-client'
import { toast } from '@/lib/toast'
import { websocketClient } from '@/lib/websocket-client'
import type { IJobQueueSectionProps, IJob, JobStatus } from '../interface'
import { getJobStatusBadgeColor } from '@/utils/formatter'

const JobQueueSection: React.FC<IJobQueueSectionProps> = ({ onJobFinished }) => {
  const [jobs, setJobs] = useState<IJob[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isActionPending, setIsActionPending] = useState<string | null>(null)
  const [isExpanded, setIsExpanded] = useState(false)
  const [isConnected, setIsConnected] = useState(false)
  const handledTerminalJobs = useRef(new Set<string>())
  const knownJobStatuses = useRef(new Map<string, JobStatus>())

  const activeJobCount = useMemo(
    () => jobs.filter((job) => job.status === 'Running' || job.status === 'Cancelling' || job.status === 'Queued').length,
    [jobs],
  )

  const applyJobRecords = useCallback((records: IJob[]) => {
    records.forEach((job) => {
      const previousStatus = knownJobStatuses.current.get(job.id)
      knownJobStatuses.current.set(job.id, job.status)
      if ((job.status === 'Completed' || job.status === 'Failed' || job.status === 'Cancelled') && !handledTerminalJobs.current.has(job.id)) {
        handledTerminalJobs.current.add(job.id)
        onJobFinished(job.sequence_id ?? '', job.status === 'Completed')
        const jobName = job.type === 'Storage' ? 'Database sync' : 'Segmentation'
        const target = job.sequence_id ? ` for sequence ${job.sequence_id}` : ''
        const wasActive = previousStatus === 'Queued' || previousStatus === 'Running' || previousStatus === 'Cancelling'
        if (wasActive && job.status === 'Completed') {
          toast.success(`${jobName} completed`, `${jobName}${target} finished successfully.`)
        } else if (wasActive && job.status === 'Failed') {
          toast.error(`${jobName} failed`, job.error || job.message || `${jobName}${target} could not be completed.`)
        }
      }
    })
    setJobs(records)
    setIsLoading(false)
  }, [onJobFinished])

  const handleJobAction = useCallback(async (event: MouseEvent<HTMLButtonElement>) => {
    const jobId = event.currentTarget.dataset.jobId
    if (!jobId) {
      return
    }

    setIsActionPending(jobId)
    try {
      await apiClient.delete(`/job/${encodeURIComponent(jobId)}`)
    } catch (error) {
      if (!axios.isAxiosError(error)) {
        toast.error('Could not cancel job', `Job ${jobId} could not be cancelled. Refresh the queue and try again.`)
      }
    } finally {
      setIsActionPending(null)
    }
  }, [])

  useEffect(() => {
    const disconnect = websocketClient.connect('/job/ws', {
      onOpen: () => setIsConnected(true),
      onMessage: (event) => {
        try {
          applyJobRecords(JSON.parse(event.data) as IJob[])
        } catch {
          toast.error('Job update unavailable', 'Received an unreadable job update.')
        }
      },
      onClose: () => {
        setIsConnected(false)
      },
    })
    return disconnect
  }, [applyJobRecords])

  return (
    <div className="fixed bottom-5 right-5 z-50 flex w-[min(420px,calc(100vw-2.5rem))] flex-col items-end gap-2 sm:bottom-7 sm:right-7">
      {isExpanded && <Card className="w-full overflow-hidden rounded-2xl border border-slate-200 bg-white p-0 shadow-xl" id="job-queue-panel">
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
          <div className="flex items-center gap-1.5 text-[11px] text-slate-400" aria-live="polite">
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
                    {job.type === 'Storage' ? 'Database sync' : job.sequence_id || 'Segmentation job'}
                  </p>
                  <Badge className={getJobStatusBadgeColor(job.status)} variant="secondary">
                    {job.status}
                  </Badge>
                </div>
                {job.status === 'Failed' && (job.error || job.message) && (
                  <p className="mt-1 truncate text-[11px] text-rose-600" title={job.error || job.message}>{job.error || job.message}</p>
                )}
                {job.status === 'Queued' ? (
                  <p className="mt-2 text-[11px] text-slate-400">Waiting for a worker</p>
                ) : (
                  <p className="mt-2 text-[11px] text-slate-400">
                    {job.type === 'Storage'
                      ? job.message || job.stage || 'Updating sequence database from storage'
                      : job.model_id || 'Segmentation'}
                  </p>
                )}
                {job.type === 'Storage' && Number(job.total ?? 0) > 0 && (
                  <p className="mt-1 text-[10px] tabular-nums text-slate-400">
                    {Number(job.completed ?? 0).toLocaleString()} / {Number(job.total).toLocaleString()} frames
                  </p>
                )}
                {((job.type === 'Storage' && (job.current_sequence || job.current_frame)) ||
                  (job.type !== 'Storage' && (job.current_camera || job.current_frame))) && (
                  <p className="mt-1 truncate text-[10px] text-slate-400">
                    {job.type === 'Storage'
                      ? job.current_sequence
                      : job.current_camera && `Camera ${job.current_camera}`}
                    {job.current_frame ? ` · Frame ${job.current_frame}` : ''}
                  </p>
                )}
                <div className="mt-2 flex items-center gap-2">
                  <Progress
                    aria-label={`${job.type === 'Storage' ? 'Database sync' : 'Segmentation'} progress`}
                    className="h-1.5 flex-1"
                    value={Number(job.progress ?? 0)}
                  />
                  <span className="w-9 shrink-0 text-right text-[10px] tabular-nums text-slate-500">
                    {Math.round(Number(job.progress ?? 0))}%
                  </span>
                  {job.status === 'Running' || job.status === 'Queued' ? (
                    <Button
                      className="h-7 cursor-pointer rounded-lg px-2 text-[11px] text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      data-job-id={job.id}
                      disabled={isActionPending === job.id}
                      onClick={handleJobAction}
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
          {isLoading && jobs.length === 0 && <p className="px-5 py-8 text-center text-sm text-slate-400 sm:px-6">Loading jobs…</p>}
        </CardContent>

        <CardFooter className="flex items-center justify-between border-t border-slate-100 p-0 px-5 py-3 text-[11px] text-slate-400 sm:px-6">
          <span>{jobs.length} recent jobs</span>
          <span className="flex items-center gap-1.5"><Clock3 className="size-3.5" /> Queue order</span>
        </CardFooter>
      </Card>}
      <Button aria-expanded={isExpanded} aria-controls="job-queue-panel" className="h-12 cursor-pointer gap-2 rounded-full bg-slate-900 px-5 text-sm font-medium text-white shadow-lg hover:bg-slate-700" onClick={() => setIsExpanded((expanded) => !expanded)}>
        <Activity className="size-4" />
        Jobs <Badge className="border-0 bg-white/15 px-2 text-white" variant="secondary">{activeJobCount}</Badge>
      </Button>
    </div>
  )
}

export default JobQueueSection

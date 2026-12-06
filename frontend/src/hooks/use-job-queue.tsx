import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { toast } from '@/lib/toast'
import { websocketClient } from '@/lib/websocket-client'
import type { IJob, IJobQueueState, JobStatus } from '@/types/job'

const ACTIVE_STATUSES = new Set<JobStatus>(['Queued', 'Running', 'Cancelling'])
const TERMINAL_STATUSES = new Set<JobStatus>(['Completed', 'Failed', 'Cancelled'])

const JobQueueContext = createContext<IJobQueueState | null>(null)

export const JobQueueProvider = ({ children }: { children: ReactNode }) => {
  const [jobs, setJobs] = useState<IJob[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isConnected, setIsConnected] = useState(false)
  const [isStorageSyncActive, setIsStorageSyncActive] = useState(false)
  const [error, setError] = useState('')
  const [lastFinishedAt, setLastFinishedAt] = useState<number | null>(null)

  const knownStatusesRef = useRef(new Map<string, JobStatus>())
  const notifiedTerminalJobsRef = useRef(new Set<string>())

  const applyJobRecords = useCallback((records: IJob[]) => {
    let anyJobFinished = false

    for (const job of records) {
      const previousStatus = knownStatusesRef.current.get(job.id)
      knownStatusesRef.current.set(job.id, job.status)

      if (TERMINAL_STATUSES.has(job.status) && !notifiedTerminalJobsRef.current.has(job.id)) {
        notifiedTerminalJobsRef.current.add(job.id)
        const wasActive = previousStatus !== undefined && ACTIVE_STATUSES.has(previousStatus)

        if (wasActive) {
          anyJobFinished = true
          const jobName = job.type === 'storage' ? 'Database sync' : 'Segmentation'
          const target = job.sequence_id ? ` for sequence ${job.sequence_id}` : ''

          if (job.status === 'Completed') {
            toast.success(`${jobName} completed`, `${jobName}${target} finished successfully.`)
          } else if (job.status === 'Failed') {
            toast.error(`${jobName} failed`, job.error || `${jobName}${target} could not be completed.`)
          }
        }
      }
    }

    if (anyJobFinished) {
      setLastFinishedAt(Date.now())
    }

    setJobs(records)
    setIsLoading(false)
    setError('')
    setIsStorageSyncActive(
      records.some((job) => job.type === 'storage' && ACTIVE_STATUSES.has(job.status)),
    )
  }, [])

  useEffect(() => {
    const disconnect = websocketClient.connect('/job/ws', {
      onOpen: () => setIsConnected(true),
      onMessage: (event) => {
        try {
          applyJobRecords(JSON.parse(event.data) as IJob[])
        } catch {
          setError('Received an unreadable job update.')
          toast.error('Job update unavailable', 'Received an unreadable job update.')
        }
      },
      onClose: () => setIsConnected(false),
    })

    return () => {
      disconnect()
    }
  }, [applyJobRecords])

  const value = useMemo<IJobQueueState>(
    () => ({
      jobs,
      isLoading,
      isConnected,
      isStorageSyncActive,
      error,
      lastFinishedAt,
    }),
    [jobs, isLoading, isConnected, isStorageSyncActive, error, lastFinishedAt],
  )

  return <JobQueueContext.Provider value={value}>{children}</JobQueueContext.Provider>
}

export const useJobQueue = (): IJobQueueState => {
  const context = useContext(JobQueueContext)
  if (!context) {
    throw new Error('useJobQueue must be used within a JobQueueProvider')
  }
  return context
}
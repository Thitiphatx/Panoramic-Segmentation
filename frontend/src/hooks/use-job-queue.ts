import { useSyncExternalStore } from 'react'
import { toast } from '@/lib/toast'
import { websocketClient } from '@/lib/websocket-client'
import type { IJob, JobStatus } from '@/types/job'

export const JOB_FINISHED_EVENT = 'segmentation-job-finished'

interface JobQueueState {
  jobs: IJob[]
  isLoading: boolean
  isConnected: boolean
  isStorageSyncActive: boolean
  error: string
}

const ACTIVE_STATUSES = new Set<JobStatus>(['Queued', 'Running', 'Cancelling'])
const TERMINAL_STATUSES = new Set<JobStatus>(['Completed', 'Failed', 'Cancelled'])

const listeners = new Set<() => void>()
const knownStatuses = new Map<string, JobStatus>()
const notifiedTerminalJobs = new Set<string>()

let disconnectSocket: (() => void) | null = null
let subscriberCount = 0

let state: JobQueueState = {
  jobs: [],
  isLoading: true,
  isConnected: false,
  isStorageSyncActive: false,
  error: '',
}

const emitChange = () => {
  for (const listener of listeners) {
    listener()
  }
}

const updateState = (partial: Partial<JobQueueState>) => {
  state = { ...state, ...partial }
  emitChange()
}

const applyJobRecords = (records: IJob[]) => {
  let hasTerminalTransition = false

  for (const job of records) {
    const previousStatus = knownStatuses.get(job.id)
    knownStatuses.set(job.id, job.status)

    if (TERMINAL_STATUSES.has(job.status) && !notifiedTerminalJobs.has(job.id)) {
      notifiedTerminalJobs.add(job.id)
      hasTerminalTransition = true
      const jobName = job.type === 'storage' ? 'Database sync' : 'Segmentation'
      const target = job.sequence_id ? ` for sequence ${job.sequence_id}` : ''
      const wasActive = previousStatus !== undefined && ACTIVE_STATUSES.has(previousStatus)

      if (wasActive && job.status === 'Completed') {
        toast.success(`${jobName} completed`, `${jobName}${target} finished successfully.`)
      } else if (wasActive && job.status === 'Failed') {
        toast.error(`${jobName} failed`, job.error || `${jobName}${target} could not be completed.`)
      }
    }
  }

  if (hasTerminalTransition && typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(JOB_FINISHED_EVENT))
  }

  updateState({
    jobs: records,
    isLoading: false,
    error: '',
    isStorageSyncActive: records.some(
      (job) => job.type === 'storage' && ACTIVE_STATUSES.has(job.status),
    ),
  })
}

const ensureSocketConnected = () => {
  if (disconnectSocket) return

  disconnectSocket = websocketClient.connect('/job/ws', {
    onOpen: () => updateState({ isConnected: true }),
    onMessage: (event) => {
      try {
        applyJobRecords(JSON.parse(event.data) as IJob[])
      } catch {
        updateState({ error: 'Received an unreadable job update.' })
        toast.error('Job update unavailable', 'Received an unreadable job update.')
      }
    },
    onClose: () => updateState({ isConnected: false }),
  })
}

const subscribe = (listener: () => void) => {
  listeners.add(listener)
  subscriberCount += 1
  ensureSocketConnected()

  return () => {
    listeners.delete(listener)
    subscriberCount -= 1
    if (subscriberCount === 0 && disconnectSocket) {
      disconnectSocket()
      disconnectSocket = null
    }
  }
}

const getSnapshot = () => state

export const useJobQueue = (): JobQueueState => useSyncExternalStore(subscribe, getSnapshot, getSnapshot)

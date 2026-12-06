export type JobStatus = 'Queued' | 'Running' | 'Cancelling' | 'Completed' | 'Cancelled' | 'Failed'
export type JobType = 'storage' | 'segment'

export interface IJob {
  id: string
  status: JobStatus
  type: JobType
  sequence_id?: string | null
  model_id?: string | null
  total: number
  completed: number
  progress: number
  current_sequence?: string | null
  current_camera?: string | null
  current_frame?: string | null
  error?: string | null
  created_at: number
  updated_at?: number | null
  started_at?: number | null
  finished_at?: number | null
}

export interface ISegmentModel {
  model_id: string
  name: string
}

export interface IJobQueueState {
  jobs: IJob[]
  isLoading: boolean
  isConnected: boolean
  isStorageSyncActive: boolean
  error: string
  lastFinishedAt: number | null
}
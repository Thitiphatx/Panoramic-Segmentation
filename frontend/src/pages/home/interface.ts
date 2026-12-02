import type { ResourceStatus } from '@/types/resource'

export interface ISequenceCameraInfo {
  raw_video?: string
  result_video?: string
  timestamps?: string
  frame_count?: number
}

export interface ISequenceInfo {
  date?: string
  frames?: number
  frame?: number
  duration?: number | string
  fps?: number
  model_id?: string
  cameras?: Record<string, ISequenceCameraInfo>
}

export interface ISequence {
  id: string
  status: ResourceStatus
  preview: string
  info: ISequenceInfo
}

export interface ITimestampEntry {
  frame_id: string
  frame_index: number
  timestamp: number
  date: string
  gps: {
    lat?: number
    lon?: number
    alt?: number
    roll?: number
    pitch?: number
    yaw?: number
    [key: string]: number | string | undefined
  }
  most_found_class: string
  classes: Record<string, number>
  class_colors?: Record<string, string>
}

export type JobStatus = 'Running' | 'Cancelling' | 'Queued' | 'Completed' | 'Cancelled' | 'Failed'
export type JobType = 'Segment' | 'Storage'

export interface IJob {
  id: string
  status: JobStatus
  type: JobType
  model_id?: string
  sequence_id?: string
  total: number
  completed: number
  current_camera?: string
  current_frame?: string
  inference_time_ms: string
  created_at: string
  message?: string
  progress: number
  stage?: string
  current_sequence?: string
  error?: string
}

export interface ISegmentModel {
  model_id: string
  name: string
}

export interface ISequenceTableSectionProps {
  isLoading: boolean
  sequences: ISequence[]
}

export interface IJobQueueSectionProps {
  onJobFinished: (sequenceId: string, completed: boolean) => void
}

export interface ISequenceOverviewSectionProps {
  onStartStorageSync: () => void
  isSubmittingStorageSync: boolean
  isStorageSyncActive: boolean
  storageSyncError: string
}
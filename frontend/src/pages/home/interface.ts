import type { ResourceStatus } from '@/types/resource'
import type { ChangeEventHandler } from 'react'

export interface ISequenceMetadata {
  preview?: string
  date?: string
  status?: ResourceStatus
  frames?: number
  frame?: number
  duration?: number | string
  storage?: string
}

export interface ISequence {
  id: string
  metadata_: ISequenceMetadata
}

export interface IFrameGPS {
  latitude?: number
  longitude?: number
  altitude?: number
  yaw?: number
  roll?: number
  pitch?: number
}

export interface IFramePath {
  raw?: string
  segmented?: string
}

export interface IFrameMetadata {
  status?: ResourceStatus
  date?: string
  gps?: IFrameGPS
  path?: IFramePath
}

export interface IFrame {
  id: string
  sequence_id: string
  metadata_: IFrameMetadata
}

export type SequenceFilter = 'All sequences' | 'Available' | 'Processing'

export type JobStatus = 'Running' | 'Cancelling' | 'Queued' | 'Completed' | 'Cancelled' | 'Failed'
export type StorageSyncStatus = 'queued' | 'running' | 'cancelling' | 'completed' | 'cancelled' | 'failed'

export interface IStorageSyncStatus {
  sync_id: string
  status: StorageSyncStatus
  stage: string
  completed: number
  total: number
  progress: number
  message: string
  current_sequence?: string
  current_frame?: string
  error?: string
}

export interface IJob {
  id: string
  sequenceId: string
  status: JobStatus
  progress: number
  model: string
  error?: string
}

export interface IJobRecord {
  job_id: string
  sequence_id: string
  model_id: string
  status: 'pending' | 'processing' | 'cancelling' | 'completed' | 'cancelled' | 'failed'
  progress?: string
  completed?: string
  total?: string
  error?: string
}

export interface ISegmentModel {
  model_id: string
  name: string
}

export interface ISequenceThumbnailProps {
  isLarge?: boolean
  scene?: 'city' | 'overcast' | 'sunset'
}

export interface ISequenceTableSectionProps {
  isLoading: boolean
  sequences: ISequence[]
  searchTerm: string
  activeFilter: SequenceFilter
  onSearchChange: ChangeEventHandler<HTMLInputElement>
  onFilterChange: (filter: SequenceFilter) => void
}

export interface IJobQueueSectionProps {
  onJobFinished: (sequenceId: string, completed: boolean) => void
}

export interface ISequenceOverviewSectionProps {
  onCancelStorageSync: () => void
  onStartStorageSync: () => void
  storageSyncStatus: IStorageSyncStatus | null
}

export interface ISummaryCardProps {
  label: string
  value: string
  detail: string
}

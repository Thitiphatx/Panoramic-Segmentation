import type { ResourceStatus } from './resource'

export interface ISequenceCameraInfo {
  raw_video?: string
  result_video?: string
  timestamps?: string
  frame_count?: number
}

export interface ISequenceInfo {
  date?: string
  address?: string
  frame_count?: number
  duration?: number
  fps?: number
  model_id?: string
  cameras?: Record<string, ISequenceCameraInfo>
}

export interface ISequence {
  id: string
  status: ResourceStatus
  csv?: string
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

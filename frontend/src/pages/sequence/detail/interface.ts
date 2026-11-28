import type { MouseEventHandler } from 'react'
import type { IFrame, ISequence } from '@/pages/home/interface'

export interface ISequenceMetadataSectionProps {
  sequence: ISequence
  onSegmentSubmitted: () => void
}

export interface ISegmentRequestSheetProps {
  sequenceId: string
  isDisabled: boolean
  onSegmentSubmitted: () => void
}

export interface IMetadataFieldProps {
  label: string
  value: string
}

export interface IFrameArtworkProps {
  scene?: 'city' | 'overcast' | 'sunset'
  frameNumber: number
  imageUrl?: string
  segmentedImageUrl?: string
  segmentationOpacity: number
}

export interface IFrameViewerSectionProps {
  sequence: ISequence
  frame: IFrame
  frameIndex: number
  isPlaying: boolean
  onTogglePlayback: () => void
}

export interface IFrameGridSectionProps {
  frames: IFrame[]
  totalFrameCount: number
  currentPage: number
  totalPageCount: number
  selectedFrameIndex: number
  onSelectFrame: MouseEventHandler<HTMLButtonElement>
  onPageChange: MouseEventHandler<HTMLButtonElement>
}

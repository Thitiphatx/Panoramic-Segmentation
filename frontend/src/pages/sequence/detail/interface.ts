import type { ISequence, ITimestampEntry } from '@/types/sequence'

export interface ISequenceMetadataSectionProps {
  sequence: ISequence
  onSegmentSubmitted: () => void
}

export interface ISegmentRequestSheetProps {
  sequenceId: string
  isDisabled: boolean
  isSegmented: boolean
  onSegmentSubmitted: () => void
}

export interface IMetadataFieldProps {
  label: string
  value: string
  isMono?: boolean
}

export interface IMultiCameraPlayerSectionProps {
  sequence: ISequence
  currentTime: number
  onTimeChange: (timeSeconds: number) => void
}

export interface IFrameDetailSectionProps {
  isSegmented: boolean
  isLoadingTimestamps: boolean
  activeEntry: ITimestampEntry | null
  sequence: ISequence
}

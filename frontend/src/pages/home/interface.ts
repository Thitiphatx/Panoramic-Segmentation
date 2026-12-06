import type { ISequence } from '@/types/sequence'

export interface ISequenceTableSectionProps {
  isLoading: boolean
  sequences: ISequence[]
}

export interface ISequenceOverviewSectionProps {
  onStartStorageSync: () => void
  isSubmittingStorageSync: boolean
  isStorageSyncActive: boolean
  storageSyncError: string
}

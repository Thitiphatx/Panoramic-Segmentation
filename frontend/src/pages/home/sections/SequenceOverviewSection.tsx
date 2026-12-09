import type React from 'react'
import { Database } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import type { ISequenceOverviewSectionProps } from '../interface'

const SequenceOverviewSection: React.FC<ISequenceOverviewSectionProps> = ({
  onStartStorageSync,
  isSubmittingStorageSync,
  isStorageSyncActive,
  storageSyncError,
}) => {
  return (
    <section aria-label="Database sync">
      <Card className="rounded-2xl border border-slate-200/80 bg-white p-0 shadow-[0_2px_10px_rgba(15,23,42,0.025)]">
        <CardHeader className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <Database aria-hidden="true" className="size-4 text-cyan-700" /> Database sync
            </h2>
            <p className="mt-1.5 text-xs text-slate-400">
              Index sequences, frames, timestamps, and GPS metadata from storage.
            </p>
          </div>
          <div className="flex flex-col items-start gap-1.5 sm:items-end">
            <Button
              className="h-10 w-fit cursor-pointer rounded-lg bg-cyan-700 px-4 text-white hover:bg-cyan-800"
              disabled={isSubmittingStorageSync || isStorageSyncActive}
              onClick={onStartStorageSync}
            >
              {isSubmittingStorageSync ? 'Submitting…' : isStorageSyncActive ? 'Syncing…' : 'Sync database'}
            </Button>
            {storageSyncError && <p className="text-xs text-red-600" role="alert">{storageSyncError}</p>}
          </div>
        </CardHeader>
      </Card>
    </section>
  )
}

export default SequenceOverviewSection

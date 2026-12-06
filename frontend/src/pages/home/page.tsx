import type React from 'react'
import { useCallback, useEffect, useState } from 'react'
import axios from 'axios'
import { JOB_FINISHED_EVENT, useJobQueue } from '@/hooks/use-job-queue'
import { toast } from '@/lib/toast'
import { jobApi, sequenceApi } from '@/services/api'
import type { ISequence } from '@/types/sequence'
import SequenceOverviewSection from './sections/SequenceOverviewSection'
import SequenceTableSection from './sections/SequenceTableSection'

const HomePage: React.FC = () => {
  const [isLoading, setIsLoading] = useState(true)
  const [sequences, setSequences] = useState<ISequence[]>([])
  const [isSubmittingStorageSync, setIsSubmittingStorageSync] = useState(false)
  const [storageSyncError, setStorageSyncError] = useState('')
  const { isStorageSyncActive, error: queueError } = useJobQueue()

  const fetchSequences = useCallback(() => {
    void sequenceApi
      .list()
      .then((data) => {
        if (data.success) {
          setSequences(data.data.map((sequence) => ({
            ...sequence,
            status: sequence.status ?? 'Not Segmented',
            info: sequence.info ?? {},
          })))
        }
      })
      .catch(() => {
        // Request errors are surfaced by the API client interceptor.
      })
      .finally(() => {
        setIsLoading(false)
      })
  }, [])

  const handleStartStorageSync = useCallback(async () => {
    setIsSubmittingStorageSync(true)
    setStorageSyncError('')
    try {
      const data = await jobApi.create({ job_type: 'storage' })
      if (!data.success) {
        setStorageSyncError(data.error || 'Could not submit database sync')
      } else {
        toast.success('Database sync submitted', 'The sequence library will update when the job finishes.')
      }
    } catch (error) {
      if (!axios.isAxiosError(error)) {
        setStorageSyncError('Could not submit database sync')
      }
    } finally {
      setIsSubmittingStorageSync(false)
    }
  }, [])

  useEffect(() => {
    void fetchSequences()
  }, [fetchSequences])

  useEffect(() => {
    const handleJobFinished = () => {
      void fetchSequences()
    }
    window.addEventListener(JOB_FINISHED_EVENT, handleJobFinished)
    return () => window.removeEventListener(JOB_FINISHED_EVENT, handleJobFinished)
  }, [fetchSequences])

  return (
    <main aria-busy={isLoading} className="mx-auto max-w-360 px-5 py-7 sm:px-8 sm:py-9 xl:px-10">
      <div className="mb-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[30px]">Sequence library</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-slate-500">
            Browse and prepare your driving sequences for panoramic semantic segmentation.
          </p>
        </div>
      </div>

      <div className="space-y-5">
        <SequenceTableSection
          isLoading={isLoading}
          sequences={sequences}
        />
        <SequenceOverviewSection
          isStorageSyncActive={isStorageSyncActive}
          isSubmittingStorageSync={isSubmittingStorageSync}
          onStartStorageSync={handleStartStorageSync}
          storageSyncError={storageSyncError || queueError}
        />
      </div>
    </main>
  )
}

export default HomePage

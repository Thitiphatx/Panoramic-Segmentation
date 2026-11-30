import { apiClient } from '@/lib/api-client'
import { websocketClient } from '@/lib/websocket-client'
import type { ApiResponse } from '@/types/response'
import type React from 'react'
import { useCallback, useEffect, useState } from 'react'
import type { IJob, ISequence } from './interface'
import SequenceOverviewSection from './sections/SequenceOverviewSection'
import SequenceTableSection from './sections/SequenceTableSection'

const HomePage: React.FC = () => {
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [sequences, setSequences] = useState<ISequence[]>([])
  const [isSubmittingStorageSync, setIsSubmittingStorageSync] = useState(false)
  const [isStorageSyncActive, setIsStorageSyncActive] = useState(false)
  const [storageSyncError, setStorageSyncError] = useState('')

  const fetchSequences = useCallback(() => {
    apiClient
      .get<ApiResponse<ISequence[]>>('/sequence')
      .then(({ data }) => {
        if (data.success) {
          setSequences(data.data.map((sequence) => ({
            ...sequence,
            status: sequence.status ?? 'Ready',
            info: sequence.info ?? {},
          })))
        }
      })
      .catch(() => {
        // TODO: handle sequences fetch error
      })
      .finally(() => {
        setIsLoading(false)
      })
  }, [])

  const handleStartStorageSync = useCallback(async () => {
    setIsSubmittingStorageSync(true)
    setStorageSyncError('')
    try {
      const { data } = await apiClient.post<ApiResponse<{ job_id: string }>>('/job/', {
        job_type: 'storage',
      })
      if (!data.success) {
        setStorageSyncError(data.error || 'Could not submit database sync')
      }
    } catch {
      setStorageSyncError('Could not submit database sync')
    } finally {
      setIsSubmittingStorageSync(false)
    }
  }, [])

  const updateStorageSyncState = useCallback((event: MessageEvent<string>) => {
    try {
      const jobs = JSON.parse(event.data) as IJob[]
      setIsStorageSyncActive(jobs.some((job) =>
        job.type === 'storage' && ['Queued', 'Running', 'Cancelling'].includes(job.status),
      ))
    } catch {
      setStorageSyncError('Could not read job queue status')
    }
  }, [])


  useEffect(() => {
    fetchSequences()
  }, [fetchSequences])

  useEffect(() => websocketClient.connect('/job/ws', {
    onMessage: updateStorageSyncState,
  }), [updateStorageSyncState])

  useEffect(() => {
    window.addEventListener('segmentation-job-finished', fetchSequences)
    return () => window.removeEventListener('segmentation-job-finished', fetchSequences)
  }, [fetchSequences])

  return (
    <main aria-busy={isLoading} className="mx-auto max-w-360 px-5 py-7 sm:px-8 sm:py-9 xl:px-10">
      <div className="mb-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.2em] text-cyan-700">
            <span className="size-1.5 rounded-full bg-cyan-500" /> DATA EXPLORER
          </div>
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
          onStartStorageSync={handleStartStorageSync}
          isSubmittingStorageSync={isSubmittingStorageSync}
          isStorageSyncActive={isStorageSyncActive}
          storageSyncError={storageSyncError}
        />
      </div>

      <footer className="flex flex-col justify-between gap-2 py-6 text-[10px] text-slate-400 sm:flex-row">
        <span>Panoramic Segmentation <span className="mx-1.5">·</span> KITTI-360 workspace</span>
        <span className="flex items-center gap-1.5">Local environment <span className="size-1.5 rounded-full bg-emerald-400" /></span>
      </footer>
    </main>
  )
}

export default HomePage

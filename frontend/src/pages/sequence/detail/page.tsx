import type React from 'react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router'
import FrameDetailSection from './sections/FrameDetailSection'
import MultiCameraPlayerSection from './sections/MultiCameraPlayerSection'
import SequenceMetadataSection from './sections/SequenceMetadataSection'
import { apiClient } from '@/lib/api-client'
import { getResourceUrl } from '@/lib/resource-url'
import type { ISequence, ITimestampEntry } from '@/pages/home/interface'
import type { ApiResponse } from '@/types/response'

const findClosestTimestampEntry = (
  entries: ITimestampEntry[],
  targetTime: number,
): ITimestampEntry | null => {
  if (entries.length === 0) return null

  let low = 0
  let high = entries.length - 1
  while (low < high) {
    const mid = Math.floor((low + high) / 2)
    if (entries[mid].timestamp < targetTime) {
      low = mid + 1
    } else {
      high = mid
    }
  }

  if (low === 0) return entries[0]
  const prev = entries[low - 1]
  const curr = entries[low]
  return Math.abs(targetTime - prev.timestamp) <= Math.abs(curr.timestamp - targetTime)
    ? prev
    : curr
}

const SequenceDetailPage: React.FC = () => {
  const { sequenceId = '' } = useParams()
  const [sequence, setSequence] = useState<ISequence | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [fetchError, setFetchError] = useState<string | null>(null)
  const [timestamps, setTimestamps] = useState<ITimestampEntry[]>([])
  const [isLoadingTimestamps, setIsLoadingTimestamps] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)

  const fetchSequence = useCallback(async () => {
    setFetchError(null)
    try {
      const { data } = await apiClient.get<ApiResponse<ISequence>>(
        `/sequence/${encodeURIComponent(sequenceId)}`,
      )
      if (data.success) {
        setSequence({
          ...data.data,
          status: data.data.status ?? 'Ready',
          info: data.data.info ?? {},
        })
      } else {
        setFetchError(data.error)
      }
    } catch {
      setFetchError('Could not load this sequence')
    } finally {
      setIsLoading(false)
    }
  }, [sequenceId])

  useEffect(() => {
    void Promise.resolve().then(fetchSequence)
  }, [fetchSequence])

  useEffect(() => {
    const handleJobFinished = () => {
      void fetchSequence()
    }
    window.addEventListener('segmentation-job-finished', handleJobFinished)
    return () => window.removeEventListener('segmentation-job-finished', handleJobFinished)
  }, [fetchSequence])

  const timestampsPath = useMemo(() => {
    if (sequence?.status !== 'Segmented') return ''
    return (
      sequence.info?.cameras?.['00']?.timestamps ||
      `result/${sequence.id}/image_00/timestamps.json`
    )
  }, [sequence])

  useEffect(() => {
    if (!timestampsPath) {
      return
    }

    let isCancelled = false

    Promise.resolve()
      .then(() => {
        if (!isCancelled) {
          setIsLoadingTimestamps(true)
        }
        return fetch(getResourceUrl(timestampsPath))
      })
      .then((response) => {
        if (!response.ok) {
          throw new Error('Failed to load timestamps.json')
        }
        return response.json() as Promise<ITimestampEntry[]>
      })
      .then((entries) => {
        if (!isCancelled && Array.isArray(entries)) {
          setTimestamps(entries)
        }
      })
      .catch(() => {
        if (!isCancelled) {
          setTimestamps([])
        }
      })
      .finally(() => {
        if (!isCancelled) {
          setIsLoadingTimestamps(false)
        }
      })

    return () => {
      isCancelled = true
    }
  }, [timestampsPath])

  const handleSegmentSubmitted = useCallback(() => {
    setSequence((current) =>
      current ? { ...current, status: 'Processing' } : current,
    )
  }, [])

  const activeEntry = useMemo(
    () => findClosestTimestampEntry(timestamps, currentTime),
    [currentTime, timestamps],
  )

  return (
    <div className="min-w-0 flex-1">
      <main className="mx-auto max-w-[1440px] space-y-6 p-4 pb-40 sm:p-6 sm:pb-36 lg:p-8 lg:pb-36">
        {isLoading ? (
          <div className="rounded-2xl border border-slate-200/80 bg-white p-8 text-sm text-slate-500">
            Loading sequence...
          </div>
        ) : fetchError || !sequence ? (
          <div className="rounded-2xl border border-slate-200/80 bg-white p-8">
            <Link
              className="mb-3 inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-500 hover:text-cyan-700"
              to="/"
            >
              <ArrowLeft className="size-3.5" /> All sequences
            </Link>
            <p className="text-sm text-red-600">{fetchError || 'Sequence not found'}</p>
          </div>
        ) : (
          <>
            <SequenceMetadataSection
              onSegmentSubmitted={handleSegmentSubmitted}
              sequence={sequence}
            />
            <MultiCameraPlayerSection
              currentTime={currentTime}
              key={sequence.id}
              onTimeChange={setCurrentTime}
              sequence={sequence}
            />
            <FrameDetailSection
              activeEntry={activeEntry}
              isLoadingTimestamps={isLoadingTimestamps}
              isSegmented={sequence.status === 'Segmented'}
            />
          </>
        )}
      </main>
    </div>
  )
}

export default SequenceDetailPage

import type React from 'react'
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router'
import FrameGridSection from './sections/FrameGridSection'
import FrameViewerSection from './sections/FrameViewerSection'
import SequenceMetadataSection from './sections/SequenceMetadataSection'
import { apiClient } from '@/lib/api-client'
import type { ApiResponse } from '@/types/response'
import type { IFrame, ISequence } from '@/pages/home/interface'
import { getResourceUrl } from '@/lib/resource-url'
import type { ResourceStatus } from '@/types/resource'

const FRAME_PAGE_SIZE = 48
const PLAYBACK_INTERVAL_MS = 100

const SequenceDetailPage: React.FC = () => {
  const { sequenceId = '' } = useParams()
  const [selectedFrameIndex, setSelectedFrameIndex] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [framePage, setFramePage] = useState(1)
  const [frames, setFrames] = useState<IFrame[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [fetchError, setFetchError] = useState<string | null>(null)
  const [sequenceStatus, setSequenceStatus] = useState<ResourceStatus>('Not Segmented')
  const [sequence, setSequence] = useState<ISequence | null>(null)
  const imagePreloads = useRef(new Map<string, Promise<void>>())

  const fetchFrames = useCallback(() => {
    setFetchError(null)
    apiClient
      .get<ApiResponse<IFrame[]>>(`/sequence/${encodeURIComponent(sequenceId)}`)
      .then(({ data }) => {
        if (data.success) {
          const sequenceFrames = [...data.data]
            .sort((firstFrame, secondFrame) => firstFrame.id.localeCompare(secondFrame.id))
          setFrames(sequenceFrames)
          setSelectedFrameIndex(0)
          setFramePage(1)
        } else {
          setFetchError(data.error)
        }
      })
      .catch(() => setFetchError('Could not load frames for this sequence'))
      .finally(() => setIsLoading(false))
  }, [sequenceId])

  const fetchSequenceMetadata = useCallback(async () => {
    try {
      const { data } = await apiClient.get<ApiResponse<ISequence[]>>('/sequence')
      if (data.success) {
        const currentSequence = data.data.find((item) => item.id === sequenceId)
        if (currentSequence) {
          setSequence({
            ...currentSequence,
            metadata_: {
              ...currentSequence.metadata_,
              status: currentSequence.metadata_.status ?? 'Not Segmented',
            },
          })
        }
        if (currentSequence?.metadata_.status) {
          setSequenceStatus(currentSequence.metadata_.status)
        }
      }
    } catch {
      return
    }
  }, [sequenceId])

  const handleSegmentSubmitted = useCallback(() => {
    setSequenceStatus('Processing')
    setSequence((currentSequence) => currentSequence
      ? {
        ...currentSequence,
        metadata_: { ...currentSequence.metadata_, status: 'Processing' },
      }
      : currentSequence)
  }, [])

  useEffect(() => {
    void Promise.resolve().then(fetchFrames)
  }, [fetchFrames])

  useEffect(() => {
    void Promise.resolve().then(fetchSequenceMetadata)
  }, [fetchSequenceMetadata])

  useEffect(() => {
    if (sequenceStatus !== 'Processing') {
      return
    }
    const intervalId = window.setInterval(() => {
      fetchFrames()
      void fetchSequenceMetadata()
    }, 5000)
    return () => window.clearInterval(intervalId)
  }, [fetchFrames, fetchSequenceMetadata, sequenceStatus])

  const handleRetryFetchFrames = useCallback(() => {
    setIsLoading(true)
    fetchFrames()
  }, [fetchFrames])

  const selectedFrame = useMemo(
    () => frames[selectedFrameIndex],
    [frames, selectedFrameIndex],
  )

  const currentPageFrames = useMemo(
    () => frames.slice((framePage - 1) * FRAME_PAGE_SIZE, framePage * FRAME_PAGE_SIZE),
    [framePage, frames],
  )

  const totalPageCount = useMemo(
    () => Math.max(1, Math.ceil(frames.length / FRAME_PAGE_SIZE)),
    [frames.length],
  )

  const advanceFrame = useCallback(() => {
    const nextFrameIndex = (selectedFrameIndex + 1) % frames.length
    setSelectedFrameIndex(nextFrameIndex)
    setFramePage(Math.floor(nextFrameIndex / FRAME_PAGE_SIZE) + 1)
  }, [frames.length, selectedFrameIndex])

  const preloadImage = useCallback((imageUrl: string) => {
    if (!imageUrl) {
      return Promise.resolve()
    }

    const existingPreload = imagePreloads.current.get(imageUrl)
    if (existingPreload) {
      return existingPreload
    }

    const image = new Image()
    image.decoding = 'async'
    const preload = new Promise<void>((resolve) => {
      image.onload = () => {
        void image.decode().catch(() => undefined).then(() => resolve())
      }
      image.onerror = () => resolve()
      image.src = imageUrl
    })
    imagePreloads.current.set(imageUrl, preload)
    return preload
  }, [])

  const handleTogglePlayback = useCallback(() => {
    setIsPlaying((currentlyPlaying) => !currentlyPlaying)
  }, [])

  useEffect(() => {
    if (!isPlaying || frames.length < 2) {
      return
    }

    let isCurrentFrame = true
    let timeoutId: number | undefined
    const nextFrame = frames[(selectedFrameIndex + 1) % frames.length]

    void preloadImage(getResourceUrl(nextFrame.metadata_.path?.raw)).then(() => {
      if (isCurrentFrame) {
        timeoutId = window.setTimeout(advanceFrame, PLAYBACK_INTERVAL_MS)
      }
    })

    return () => {
      isCurrentFrame = false
      if (timeoutId !== undefined) {
        window.clearTimeout(timeoutId)
      }
    }
  }, [advanceFrame, frames, isPlaying, preloadImage, selectedFrameIndex])

  useEffect(() => {
    if (!isPlaying || frames.length < 2) {
      return
    }

    const upcomingFrames = Array.from({ length: 4 }, (_, offset) => frames[(selectedFrameIndex + offset + 1) % frames.length])
    upcomingFrames.forEach((frame) => {
      const rawImageUrl = getResourceUrl(frame.metadata_.path?.raw)
      const segmentedImageUrl = getResourceUrl(frame.metadata_.path?.segmented)
      if (rawImageUrl) {
        void preloadImage(rawImageUrl)
      }
      if (segmentedImageUrl) {
        void preloadImage(segmentedImageUrl)
      }
    })
  }, [frames, isPlaying, preloadImage, selectedFrameIndex])

  const handleSelectFrame = useCallback((event: MouseEvent<HTMLButtonElement>) => {
    const frameIndex = Number(event.currentTarget.dataset.frameIndex)

    if (Number.isInteger(frameIndex) && frameIndex >= 0) {
      setSelectedFrameIndex(frameIndex)
      setFramePage(Math.floor(frameIndex / FRAME_PAGE_SIZE) + 1)
    }
  }, [])

  const handlePageChange = useCallback((event: MouseEvent<HTMLButtonElement>) => {
    const nextPage = Number(event.currentTarget.value)

    if (Number.isInteger(nextPage) && nextPage >= 1 && nextPage <= totalPageCount) {
      setFramePage(nextPage)
      setSelectedFrameIndex((nextPage - 1) * FRAME_PAGE_SIZE)
    }
  }, [totalPageCount])

  return (
    <main className="mx-auto max-w-375 space-y-5 px-4 py-5 sm:px-7 sm:py-7 xl:px-10">
      {isLoading ? (
        <section aria-live="polite" className="rounded-2xl border border-slate-200 bg-white px-6 py-16 text-center text-sm text-slate-500">
          Loading sequence frames…
        </section>
      ) : fetchError ? (
        <section aria-live="polite" className="rounded-2xl border border-slate-200 bg-white px-6 py-16 text-center">
          <h1 className="text-lg font-semibold text-slate-800">Could not load sequence frames</h1>
          <p className="mt-2 text-sm text-slate-500">{fetchError}</p>
          <button className="mt-5 cursor-pointer text-sm font-medium text-cyan-700 hover:text-cyan-800" onClick={handleRetryFetchFrames} type="button">Try again</button>
        </section>
      ) : sequence && selectedFrame ? (
        <>
          <SequenceMetadataSection onSegmentSubmitted={handleSegmentSubmitted} sequence={sequence} />
          <FrameViewerSection
            frame={selectedFrame}
            frameIndex={selectedFrameIndex}
            isPlaying={isPlaying}
            onTogglePlayback={handleTogglePlayback}
            sequence={sequence}
          />
          <FrameGridSection
            currentPage={framePage}
            frames={currentPageFrames}
            onPageChange={handlePageChange}
            onSelectFrame={handleSelectFrame}
            selectedFrameIndex={selectedFrameIndex}
            totalFrameCount={frames.length}
            totalPageCount={totalPageCount}
          />
        </>
      ) : (
        <section className="rounded-2xl border border-slate-200 bg-white px-6 py-16 text-center">
          <h1 className="text-lg font-semibold text-slate-800">Sequence not found</h1>
          <p className="mt-2 text-sm text-slate-500">No frames were found for this sequence.</p>
          <Link className="mt-5 inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-cyan-700 hover:text-cyan-800" to="/">
            <ArrowLeft className="size-4" /> Return to sequence library
          </Link>
        </section>
      )}
    </main>
  )
}

export default SequenceDetailPage

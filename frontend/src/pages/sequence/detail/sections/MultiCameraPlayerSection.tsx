import type React from 'react'
import { useCallback, useMemo, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Eye, EyeOff, Pause, Play } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { getResourceUrl } from '@/lib/resource-url'
import { formatDuration } from '@/utils/formatter'
import type { IMultiCameraPlayerSectionProps } from '../interface'

const CAMERAS = [
  { id: '00', label: 'Camera 00', subtitle: 'Perspective' },
  { id: '02', label: 'Camera 02', subtitle: 'Fisheye Left (Undistorted)' },
  { id: '03', label: 'Camera 03', subtitle: 'Fisheye Right (Undistorted)' },
] as const

const PLAYBACK_RATES = [0.5, 1, 1.5, 2] as const

const MultiCameraPlayerSection: React.FC<IMultiCameraPlayerSectionProps> = ({
  sequence,
  currentTime,
  onTimeChange,
}) => {
  const [isPlaying, setIsPlaying] = useState(false)
  const [duration, setDuration] = useState(0)
  const [overlayOpacity, setOverlayOpacity] = useState(55)
  const [showOverlay, setShowOverlay] = useState(true)
  const [playbackRate, setPlaybackRate] = useState<number>(1)

  const rawVideoRefs = useRef<Record<string, HTMLVideoElement | null>>({})
  const resultVideoRefs = useRef<Record<string, HTMLVideoElement | null>>({})
  const pendingSeekTimeRef = useRef<number | null>(null)
  const actionIdRef = useRef(0)
  const playingIntentRef = useRef(false)

  const waitForVideos = useCallback(async (videos: HTMLVideoElement[], eventName: 'seeked' | 'canplay') => {
    await Promise.all(videos.map((video) => {
      const isReady = eventName === 'seeked'
        ? !video.seeking
        : video.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA
      if (isReady) return Promise.resolve()

      return new Promise<void>((resolve) => {
        const finish = () => {
          video.removeEventListener(eventName, finish)
          video.removeEventListener('error', finish)
          resolve()
        }
        video.addEventListener(eventName, finish, { once: true })
        video.addEventListener('error', finish, { once: true })
      })
    }))
  }, [])

  const setVideosTime = useCallback((videos: HTMLVideoElement[], targetTime: number) => {
    for (const video of videos) {
      if (Math.abs(video.currentTime - targetTime) > 0.01) video.currentTime = targetTime
    }
  }, [])

  const playTogether = useCallback(async (videos: HTMLVideoElement[], actionId: number) => {
    await waitForVideos(videos, 'canplay')
    if (actionId !== actionIdRef.current || !playingIntentRef.current) return
    for (const video of videos) {
      video.defaultPlaybackRate = playbackRate
      video.playbackRate = playbackRate
    }
    await Promise.allSettled(videos.map((video) => video.play()))
    if (actionId === actionIdRef.current && playingIntentRef.current) setIsPlaying(true)
  }, [playbackRate, waitForVideos])

  const isSegmented = sequence.status === 'Segmented'
  const fps = sequence.info?.fps && sequence.info.fps > 0 ? sequence.info.fps : 10

  const cameraSources = useMemo(() => {
    return CAMERAS.map((cam) => {
      const camInfo = sequence.info?.cameras?.[cam.id]
      const rawPath = camInfo?.raw_video || `result/${sequence.id}/image_${cam.id}/raw.mp4`
      const resultPath = camInfo?.result_video || `result/${sequence.id}/image_${cam.id}/result.mp4`
      return {
        ...cam,
        rawUrl: getResourceUrl(rawPath),
        resultUrl: isSegmented ? getResourceUrl(resultPath) : '',
      }
    })
  }, [isSegmented, sequence.id, sequence.info?.cameras])

  const getAllVideos = useCallback((): HTMLVideoElement[] => {
    const videos: HTMLVideoElement[] = []
    for (const cam of CAMERAS) {
      const raw = rawVideoRefs.current[cam.id]
      if (raw) videos.push(raw)
      const result = resultVideoRefs.current[cam.id]
      if (result) videos.push(result)
    }
    return videos
  }, [])

  const syncAllToTime = useCallback((targetTime: number) => {
    const actionId = ++actionIdRef.current
    const videos = getAllVideos()
    const clamped = Math.max(0, duration > 0 ? Math.min(targetTime, duration) : targetTime)
    for (const video of videos) video.pause()
    const master = rawVideoRefs.current['00']
    if (master && Math.abs(master.currentTime - clamped) > 0.01) {
      pendingSeekTimeRef.current = clamped
    } else if (
      pendingSeekTimeRef.current !== null &&
      Math.abs(pendingSeekTimeRef.current - clamped) > 0.01
    ) {
      pendingSeekTimeRef.current = null
    }
    setVideosTime(videos, clamped)
    onTimeChange(clamped)
    void waitForVideos(videos, 'seeked').then(() => {
      if (actionId === actionIdRef.current && playingIntentRef.current) void playTogether(videos, actionId)
    })
  }, [duration, getAllVideos, onTimeChange, playTogether, setVideosTime, waitForVideos])

  const handleTogglePlay = useCallback(async () => {
    const videos = getAllVideos()
    if (videos.length === 0) return

    if (isPlaying) {
      ++actionIdRef.current
      playingIntentRef.current = false
      for (const video of videos) {
        video.pause()
      }
      setIsPlaying(false)
      const master = rawVideoRefs.current['00']
      if (master) {
        syncAllToTime(master.currentTime)
      }
      return
    }

    const master = rawVideoRefs.current['00']
    const startTime = master ? master.currentTime : currentTime
    syncAllToTime(startTime)
    const actionId = actionIdRef.current
    playingIntentRef.current = true

    for (const video of videos) video.playbackRate = playbackRate
    await waitForVideos(videos, 'seeked')
    await playTogether(videos, actionId)
  }, [currentTime, getAllVideos, isPlaying, playbackRate, playTogether, syncAllToTime, waitForVideos])

  const handleStepFrame = useCallback((direction: -1 | 1) => {
    if (isPlaying) {
      for (const video of getAllVideos()) {
        video.pause()
      }
      setIsPlaying(false)
    }
    const master = rawVideoRefs.current['00']
    const baseTime = master ? master.currentTime : currentTime
    syncAllToTime(baseTime + direction / fps)
  }, [currentTime, fps, getAllVideos, isPlaying, syncAllToTime])

  const handleRateChange = useCallback((nextRate: number) => {
    setPlaybackRate(nextRate)
    for (const video of getAllVideos()) {
      video.defaultPlaybackRate = nextRate
      video.playbackRate = nextRate
    }
  }, [getAllVideos])

  const handleMasterTimeUpdate = useCallback(() => {
    const master = rawVideoRefs.current['00']
    if (!master || master.seeking || pendingSeekTimeRef.current !== null) return
    const masterTime = master.currentTime
    onTimeChange(masterTime)

    for (const video of getAllVideos()) {
      if (video !== master && Math.abs(video.currentTime - masterTime) > 0.15) {
        video.currentTime = masterTime
      }
    }
  }, [getAllVideos, onTimeChange])

  const handleMasterSeeked = useCallback(() => {
    const master = rawVideoRefs.current['00']
    if (!master) return

    const pendingSeekTime = pendingSeekTimeRef.current
    if (pendingSeekTime !== null && Math.abs(master.currentTime - pendingSeekTime) > 0.05) {
      master.currentTime = pendingSeekTime
      return
    }

    pendingSeekTimeRef.current = null
    const masterTime = master.currentTime
    for (const video of getAllVideos()) {
      if (video !== master && Math.abs(video.currentTime - masterTime) > 0.15) {
        video.currentTime = masterTime
      }
    }
    onTimeChange(masterTime)
  }, [getAllVideos, onTimeChange])

  const handleMasterEnded = useCallback(() => {
    ++actionIdRef.current
    playingIntentRef.current = false
    for (const video of getAllVideos()) {
      video.pause()
    }
    setIsPlaying(false)
  }, [getAllVideos])

  const handleBuffering = useCallback((event: React.SyntheticEvent<HTMLVideoElement>) => {
    if (!playingIntentRef.current) return
    const videos = getAllVideos()
    for (const video of videos) video.pause()
    setIsPlaying(false)
    void playTogether(videos, actionIdRef.current)
    void event
  }, [getAllVideos, playTogether])

  return (
    <section aria-labelledby="multi-camera-viewer-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[10px] font-semibold tracking-[0.18em] text-cyan-700">MULTI-CAMERA VIEWER</p>
          <h2 className="mt-1 text-base font-semibold text-slate-900" id="multi-camera-viewer-heading">
            Synchronized 3-Camera Stream
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button
            className="h-8 cursor-pointer gap-1.5 border-slate-200 text-xs text-slate-700 hover:bg-slate-50"
            disabled={!isSegmented}
            onClick={() => setShowOverlay((prev) => !prev)}
            size="sm"
            type="button"
            variant="outline"
          >
            {showOverlay ? <Eye className="size-3.5" /> : <EyeOff className="size-3.5" />}
            {showOverlay ? 'Overlay on' : 'Overlay off'}
          </Button>
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <span>Opacity</span>
            <input
              aria-label="Segmentation overlay opacity"
              className="h-1.5 w-24 cursor-pointer accent-cyan-700"
              disabled={!isSegmented || !showOverlay}
              max={100}
              min={0}
              onChange={(event) => setOverlayOpacity(Number(event.target.value))}
              type="range"
              value={overlayOpacity}
            />
            <span className="w-8 text-right tabular-nums text-slate-500">{overlayOpacity}%</span>
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {cameraSources.map((cam) => (
          <Card
            className={`overflow-hidden rounded-2xl border border-slate-200/80 bg-slate-950 p-0 shadow-[0_2px_10px_rgba(15,23,42,0.025)] ${cam.id === '00' ? 'lg:col-span-2' : ''}`}
            key={cam.id}
          >
            <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-2.5">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-white">{cam.label}</span>
                <span className="text-[11px] text-slate-400">{cam.subtitle}</span>
              </div>
              <span className="text-[11px] font-medium text-cyan-400">
                {cam.resultUrl && showOverlay ? 'RAW + SEGMENT' : 'RAW'}
              </span>
            </div>

            <div className="relative w-full bg-slate-950">
              <video
                className="h-full w-full object-contain"
                muted
                onWaiting={handleBuffering}
                onStalled={handleBuffering}
                onCanPlay={() => {
                  if (playingIntentRef.current) void playTogether(getAllVideos(), actionIdRef.current)
                }}
                onEnded={cam.id === '00' ? handleMasterEnded : undefined}
                onLoadedMetadata={
                  cam.id === '00'
                    ? (event) => setDuration(event.currentTarget.duration || 0)
                    : undefined
                }
                onTimeUpdate={cam.id === '00' ? handleMasterTimeUpdate : undefined}
                onSeeked={cam.id === '00' ? handleMasterSeeked : undefined}
                playsInline
                preload="auto"
                ref={(element) => {
                  rawVideoRefs.current[cam.id] = element
                }}
                src={cam.rawUrl}
              />

              {cam.resultUrl && (
                <video
                  className="pointer-events-none absolute inset-0 h-full w-full object-contain transition-opacity duration-150"
                  muted
                  onWaiting={handleBuffering}
                  onStalled={handleBuffering}
                  onCanPlay={() => {
                    if (playingIntentRef.current) void playTogether(getAllVideos(), actionIdRef.current)
                  }}
                  playsInline
                  preload="auto"
                  ref={(element) => {
                    resultVideoRefs.current[cam.id] = element
                  }}
                  src={cam.resultUrl}
                  style={{ opacity: showOverlay ? overlayOpacity / 100 : 0 }}
                />
              )}
            </div>
          </Card>
        ))}
      </div>

      <div className="fixed inset-x-0 bottom-0 z-50 px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-6">
      <Card className="mx-auto max-w-[1440px] rounded-2xl border border-slate-200/90 bg-white/95 p-4 shadow-[0_-4px_24px_rgba(15,23,42,0.12)] backdrop-blur-md">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="flex items-center gap-1.5">
            <Button
              aria-label="Previous frame"
              className="size-9 cursor-pointer border-slate-200 text-slate-700 hover:bg-slate-50"
              onClick={() => handleStepFrame(-1)}
              size="icon"
              type="button"
              variant="outline"
            >
              <ChevronLeft className="size-4" />
            </Button>
            <Button
              aria-label={isPlaying ? 'Pause all cameras' : 'Play all cameras'}
              className="h-9 cursor-pointer gap-1.5 bg-cyan-700 px-4 text-white hover:bg-cyan-800"
              onClick={() => void handleTogglePlay()}
              type="button"
            >
              {isPlaying ? <Pause className="size-4" /> : <Play className="size-4" />}
            </Button>
            <Button
              aria-label="Next frame"
              className="size-9 cursor-pointer border-slate-200 text-slate-700 hover:bg-slate-50"
              onClick={() => handleStepFrame(1)}
              size="icon"
              type="button"
              variant="outline"
            >
              <ChevronRight className="size-4" />
            </Button>
          </div>

          <div className="flex flex-1 items-center gap-3">
            <span className="w-12 text-right text-xs tabular-nums text-slate-600">
              {formatDuration(currentTime)}
            </span>
            <input
              aria-label="Seek all camera videos"
              className="h-1.5 flex-1 cursor-pointer accent-cyan-700"
              max={duration || 0}
              min={0}
              onChange={(event) => syncAllToTime(Number(event.target.value))}
              step={1 / fps}
              type="range"
              value={Math.min(currentTime, duration || currentTime)}
            />
            <span className="w-12 text-xs tabular-nums text-slate-400">
              {formatDuration(duration)}
            </span>
          </div>

          <div className="flex items-center gap-1">
            {PLAYBACK_RATES.map((rate) => (
              <Button
                className={`h-8 cursor-pointer px-2.5 text-xs ${
                  playbackRate === rate
                    ? 'bg-cyan-700 text-white hover:bg-cyan-800'
                    : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                }`}
                key={rate}
                onClick={() => handleRateChange(rate)}
                size="sm"
                type="button"
                variant={playbackRate === rate ? 'default' : 'outline'}
              >
                {rate}x
              </Button>
            ))}
          </div>
        </div>
      </Card>
      </div>
    </section>
  )
}

export default MultiCameraPlayerSection

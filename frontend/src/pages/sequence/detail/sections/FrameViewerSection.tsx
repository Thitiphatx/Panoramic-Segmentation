import type React from 'react'
import { useCallback, useState } from 'react'
import { Pause, Play } from 'lucide-react'
import FrameArtwork from './FrameArtwork'
import type { IFrameViewerSectionProps } from '../interface'
import MetadataItem from './MetadataItem'
import { getResourceUrl } from '@/lib/resource-url'

const FrameViewerSection: React.FC<IFrameViewerSectionProps> = ({ sequence, frame, frameIndex, isPlaying, onTogglePlayback }) => {
  const [segmentationOpacity, setSegmentationOpacity] = useState<number>(50)
  const rawImageUrl = getResourceUrl(frame.metadata_.path?.raw)

  const handleOpacityChange = useCallback((event: React.ChangeEvent<HTMLInputElement>) => {
    setSegmentationOpacity(Number(event.currentTarget.value))
  }, [])

  return (
    <section aria-label="Full frame view and frame metadata" className="grid gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(260px,0.8fr)]">
      <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[0_2px_10px_rgba(15,23,42,0.025)]">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:px-6">
          <div>
            <h2 className="text-sm font-semibold text-slate-800">Full frame view</h2>
            <p className="mt-1 text-[11px] text-slate-400">Frame {frame.id} <span className="mx-1">·</span> {sequence.id}</p>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <button
              aria-label={isPlaying ? 'Pause playback' : 'Play sequence'}
              className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
              onClick={onTogglePlayback}
              type="button"
            >
              {isPlaying ? <Pause aria-hidden="true" className="size-3.5" /> : <Play aria-hidden="true" className="size-3.5" />}
              {isPlaying ? 'Pause' : 'Play'}
            </button>
            <label className="flex min-w-48 items-center gap-3 text-xs text-slate-500">
              <span className="whitespace-nowrap">Result opacity</span>
              <input
                aria-label="Segmentation result opacity"
                className="h-1.5 w-28 cursor-pointer accent-cyan-700 disabled:cursor-not-allowed disabled:opacity-40"
                disabled={!frame.metadata_.path?.segmented}
                max="100"
                min="0"
                onChange={handleOpacityChange}
                type="range"
                value={segmentationOpacity}
              />
              <span className="w-8 text-right tabular-nums">{segmentationOpacity}%</span>
            </label>
          </div>
        </div>

        <div className="relative aspect-[16/7] min-h-[230px] overflow-hidden bg-slate-800 sm:min-h-[300px]">
          <FrameArtwork
            frameNumber={frameIndex}
            imageUrl={rawImageUrl}
            segmentedImageUrl={frame.metadata_.path?.segmented}
            segmentationOpacity={segmentationOpacity}
          />
          <span className="absolute left-4 top-4 rounded-md bg-slate-950/70 px-2.5 py-1.5 text-[10px] font-medium tracking-wide text-white">
            {frame.metadata_.path?.segmented ? 'RAW + SEGMENTATION' : 'RAW CAMERA'}
          </span>
          {!frame.metadata_.path?.segmented && (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-950/35 p-6 text-center">
              <p className="max-w-sm rounded-lg bg-slate-950/75 px-4 py-3 text-sm font-medium text-white" role="status">
                {frame.metadata_.status === 'Processing' ? 'Segmentation is processing for this frame.' : 'No segmentation result is available for this frame yet.'}
              </p>
            </div>
          )}
        </div>
      </div>

      <aside className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_2px_10px_rgba(15,23,42,0.025)] sm:p-6">
        <div>
          <p className="text-[10px] font-semibold tracking-[0.15em] text-slate-400">FRAME METADATA</p>
          <h2 className="mt-1.5 text-base font-semibold text-slate-800">{frame.id}</h2>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 border-y border-slate-100 py-4">
          <MetadataItem label="Latitude" value={String(frame.metadata_.gps?.latitude ?? '—')} />
          <MetadataItem label="Longitude" value={String(frame.metadata_.gps?.longitude ?? '—')} />
          <MetadataItem label="Yaw" value={String(frame.metadata_.gps?.yaw ?? '—')} />
          <MetadataItem label="Roll" value={String(frame.metadata_.gps?.roll ?? '—')} />
          <MetadataItem label="Pitch" value={String(frame.metadata_.gps?.pitch ?? '—')} />
        </div>
      </aside>
    </section>
  )
}



export default FrameViewerSection

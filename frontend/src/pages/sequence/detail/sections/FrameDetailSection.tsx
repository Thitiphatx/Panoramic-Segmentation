import { Card } from '@/components/ui/card'
import { formatCoord, formatMetric, getClassColor } from '@/utils/formatter'
import type React from 'react'
import { useCallback, useMemo, useState } from 'react'
import type { IFrameDetailSectionProps } from '../interface'
import MetadataItem from './MetadataItem'
import { Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { apiClient } from '@/lib/api-client'
import type { ApiResponse } from '@/types/response'
import { getResourceUrl } from '@/utils/utils'

const FrameDetailSection: React.FC<IFrameDetailSectionProps> = ({
  isSegmented,
  isLoadingTimestamps,
  activeEntry,
  sequence
}) => {
  const [isLoading, setIsLoading] = useState<boolean>(false)

  const isExportDisable = useMemo(()=> (isLoading || sequence.status !== 'Segmented'), [isLoading, sequence.csv])

  const sortedClasses = useMemo(() => {
    if (!activeEntry?.classes) return []
    return Object.entries(activeEntry.classes).sort(([, a], [, b]) => b - a)
  }, [activeEntry])

  const handleExportCSV = useCallback(async () => {
    try {
      setIsLoading(true)
      let path = sequence.csv;
      if (!path) {
        const { data } = await apiClient<ApiResponse<string>>(`/sequence/${sequence.id}/csv`);
        if (data.success) {
          path = data.data
        }
      }
      const fullUrl = getResourceUrl(path)
      window.open(fullUrl, "_blank")
    } catch {
      //
    } finally {
      setIsLoading(false)
    }
  }, [sequence.csv, sequence.id])

  return (
    <section aria-labelledby="frame-detail-heading">
      <Card className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_2px_10px_rgba(15,23,42,0.025)] sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[10px] font-semibold tracking-[0.18em] text-cyan-700">FRAME DETAIL</p>
            <h2 className="mt-1 text-base font-semibold text-slate-900" id="frame-detail-heading">
              Paused Frame Telemetry &amp; Class Coverage
            </h2>
          </div>
          {activeEntry && (
            <span className="rounded-md bg-slate-100 px-2.5 py-1 font-mono text-xs text-slate-700">
              Frame {activeEntry.frame_id} · {activeEntry.timestamp.toFixed(2)}s
            </span>
          )}
        </div>

        {!isSegmented ? (
          <p className="mt-4 border-t border-slate-100 pt-4 text-sm text-slate-500">
            Run segmentation on this sequence to inspect per-frame GPS coordinates and class coverage.
          </p>
        ) : isLoadingTimestamps ? (
          <p className="mt-4 border-t border-slate-100 pt-4 text-sm text-slate-500">
            Loading frame timestamps...
          </p>
        ) : !activeEntry ? (
          <p className="mt-4 border-t border-slate-100 pt-4 text-sm text-slate-500">
            No timestamp metadata available for the current playback position.
          </p>
        ) : (
          <>
            <div className="mt-5 grid grid-cols-2 gap-x-4 gap-y-5 border-t border-slate-100 pt-5 sm:grid-cols-4 xl:grid-cols-8">
              <MetadataItem isMono label="Frame ID" value={activeEntry.frame_id} />
              <MetadataItem isMono label="Video Time" value={`${activeEntry.timestamp.toFixed(2)}s`} />
              <MetadataItem isMono label="Latitude" value={formatCoord(activeEntry.gps?.lat)} />
              <MetadataItem isMono label="Longitude" value={formatCoord(activeEntry.gps?.lon)} />
              <MetadataItem isMono label="Altitude" value={formatMetric(activeEntry.gps?.alt)} />
              <MetadataItem isMono label="Yaw" value={formatMetric(activeEntry.gps?.yaw)} />
              <MetadataItem isMono label="Roll" value={formatMetric(activeEntry.gps?.roll)} />
              <MetadataItem label="Top Class" value={activeEntry.most_found_class || '—'} />
            </div>

            {sortedClasses.length > 0 && (
              <div className="mt-6 border-t border-slate-100 pt-5">
                <div className='flex justify-between items-center'>
                  <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                    Detected Classes
                  </p>
                  <Button onClick={handleExportCSV} disabled={isExportDisable}><Download /> {isExportDisable ? "Require Segmentation" : "Export as CSV"}</Button>
                </div>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {sortedClasses.map(([className, percentage]) => (
                    <div className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2.5" key={className}>
                      <div className="flex items-center justify-between text-xs">
                        <span className="flex items-center gap-2 font-medium capitalize text-slate-700">
                          <span
                            aria-hidden="true"
                            className="size-3 shrink-0 rounded-sm border border-black/10"
                            style={{ backgroundColor: getClassColor(className, activeEntry.class_colors) }}
                          />
                          {className}
                        </span>
                        <span className="tabular-nums text-slate-500">{percentage.toFixed(2)}%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                        <div
                          className="h-full rounded-full"
                          style={{
                            backgroundColor: getClassColor(className, activeEntry.class_colors),
                            width: `${Math.min(100, Math.max(0, percentage))}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </Card>
    </section>
  )
}

export default FrameDetailSection

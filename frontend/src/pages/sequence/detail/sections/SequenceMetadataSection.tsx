import { Badge } from '@/components/ui/badge'
import { formatDateTime, formatDuration, getStatusBadgeColor } from '@/utils/formatter'
import { ArrowLeft } from 'lucide-react'
import type React from 'react'
import { Link } from 'react-router'
import type { ISequenceMetadataSectionProps } from '../interface'
import MetadataItem from './MetadataItem'
import SegmentRequestSheet from './SegmentRequestSheet'

const SequenceMetadataSection: React.FC<ISequenceMetadataSectionProps> = ({
  sequence,
  onSegmentSubmitted,
}) => {
  const status = sequence.status ?? 'Not Segmented'
  const address = sequence.info?.address?.trim()

  return (
    <section
      aria-labelledby="sequence-metadata-heading"
      className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_2px_10px_rgba(15,23,42,0.025)] sm:p-6"
    >
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-start">
        <div>
          <Link
            className="mb-4 inline-flex cursor-pointer items-center gap-2 rounded-md text-xs font-medium text-slate-500 hover:text-cyan-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-600"
            to="/"
          >
            <ArrowLeft className="size-3.5" /> All sequences
          </Link>
          <p className="text-[10px] font-semibold tracking-[0.18em] text-cyan-700">SEQUENCE METADATA</p>
          <h1
            className="mt-2 break-all text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl"
            id="sequence-metadata-heading"
          >
            {sequence.id}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            {formatDateTime(sequence.info?.date)}
            {address && (
              <>
                <span className="mx-1.5 text-slate-300">·</span>
                {address}
              </>
            )}
          </p>
        </div>
        <div className="flex flex-col items-start gap-3 md:items-end">
          <Badge className={getStatusBadgeColor(status)}>{status}</Badge>
          <SegmentRequestSheet
            isDisabled={status === 'Processing'}
            isSegmented={status === 'Segmented'}
            onSegmentSubmitted={onSegmentSubmitted}
            sequenceId={sequence.id}
          />
        </div>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-x-4 gap-y-5 border-t border-slate-100 pt-5 sm:grid-cols-4">
        <MetadataItem label="Frame count" value={(sequence.info?.frame_count ?? 0).toLocaleString()} />
        <MetadataItem
          label="Duration"
          value={typeof sequence.info?.duration === 'number' ? formatDuration(sequence.info.duration) : '—'}
        />
        <MetadataItem label="FPS" value={sequence.info?.fps ? `${sequence.info.fps}` : '—'} />
        <MetadataItem isMono label="Model" value={sequence.info?.model_id ?? '—'} />
      </div>
    </section>
  )
}

export default SequenceMetadataSection

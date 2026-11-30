import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { getResourceUrl } from '@/lib/resource-url'
import { formatDateTime, formatDuration } from '@/utils/formatter'
import type React from 'react'
import { Link } from 'react-router'
import type { ISequenceTableSectionProps } from '../interface'

const SequenceTableSection: React.FC<ISequenceTableSectionProps> = ({
  isLoading,
  sequences,
}) => {

  return (
    <Card className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-0 shadow-[0_2px_10px_rgba(15,23,42,0.025)]">
      <CardHeader className="flex flex-col gap-4 border-b border-slate-100 p-5 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-semibold text-slate-800" id="sequence-table-heading">All sequences</h2>
            <Badge className="border-0 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500" variant="secondary">
              {sequences.length}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-400">Synced KITTI-360 drives ready for inspection</p>
        </div>
      </CardHeader>
      <CardContent className="overflow-x-auto p-0">
        <Table className="w-full min-w-190 border-collapse text-left">
          <TableHeader>
            <TableRow className="border-b border-slate-100 bg-slate-50/70 hover:bg-slate-50/70">
              <TableHead className="px-6 py-3.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">Sequence name</TableHead>
              <TableHead className="px-4 py-3.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">Frames</TableHead>
              <TableHead className="px-4 py-3.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">Duration</TableHead>
              <TableHead className="px-4 py-3.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody className="divide-y divide-slate-100">
            {isLoading ? (
              <TableRow className="hover:bg-transparent">
                <TableCell className="px-6 py-10" colSpan={4}>
                  <Empty className="w-full">
                    <EmptyHeader>
                      <EmptyMedia variant="icon">
                        <Spinner />
                      </EmptyMedia>
                      <EmptyTitle>Processing your request</EmptyTitle>
                      <EmptyDescription>
                        Please wait while we process your request. Do not refresh the page.
                      </EmptyDescription>
                    </EmptyHeader>
                    <EmptyContent>
                      <Button size="sm" variant="outline">
                        Cancel
                      </Button>
                    </EmptyContent>
                  </Empty>
                </TableCell>
              </TableRow>
            ) : sequences.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell className="px-6 py-14 text-center text-sm text-slate-400" colSpan={4}>
                  No sequences data in the storage. Try a different name or filter.
                </TableCell>
              </TableRow>
            ) : (
              sequences.map((sequence) => {
                const sequenceStatus = sequence.status ?? 'Ready'
                return (
                  <TableRow className="transition hover:bg-slate-50/70" key={sequence.id}>
                    <TableCell className="px-6 py-3.5">
                      <Link
                        className="group flex cursor-pointer items-center gap-3 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-cyan-600"
                        to={`/sequences/${encodeURIComponent(sequence.id)}`}
                      >
                        <img alt="" className="h-11 w-16 rounded object-cover" src={getResourceUrl(sequence.preview)} />
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-slate-700 group-hover:text-cyan-700">{sequence.id}</p>
                          <p className="mt-1 text-[11px] text-slate-400">{formatDateTime(sequence.info?.date)}</p>
                        </div>
                      </Link>
                    </TableCell>
                    <TableCell className="px-4 py-3.5 text-right text-xs tabular-nums text-slate-600">
                      {(sequence.info?.frames ?? sequence.info?.frame ?? 0).toLocaleString()}
                    </TableCell>
                    <TableCell className="px-4 py-3.5 text-right text-xs tabular-nums text-slate-600">
                      {typeof sequence.info?.duration === 'number' ? formatDuration(sequence.info.duration) : sequence.info?.duration ?? '—'}
                    </TableCell>
                    <TableCell className="px-4 py-3.5"><Badge className={`${sequenceStatus === 'Processing' ? 'bg-orange-50 text-orange-700' : sequenceStatus === 'Segmented' ? 'bg-green-50 text-green-700' : 'bg-slate-100 text-slate-700'}`} variant="secondary">{sequenceStatus}</Badge></TableCell>
                  </TableRow>
                )
              })
            )}
          </TableBody>
        </Table>
      </CardContent>

      <CardFooter className="flex flex-col gap-3 border-t border-slate-100 p-0 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-center gap-2 text-[11px] text-slate-400">
          <span className="size-1.5 rounded-full bg-emerald-400" /> Dataset ready
        </div>
      </CardFooter>
    </Card>
  )
}

export default SequenceTableSection

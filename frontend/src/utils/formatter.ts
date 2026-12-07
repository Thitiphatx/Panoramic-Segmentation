import { CITYSCAPES_CLASS_COLORS, CITYSCAPES_CLASS_IDS } from '@/constants/segmentation'
import type { JobStatus } from '@/types/job'
import type { ResourceStatus } from '@/types/resource'

export const formatDuration = (durationInSeconds: number): string => {
  const totalSeconds = Math.round(durationInSeconds)
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60

  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

export const formatDateTime = (dateStr?: string): string => {
  if (!dateStr) return 'Date unavailable'
  const date = new Date(dateStr)
  if (Number.isNaN(date.getTime())) return 'Date unavailable'
  const day = String(date.getDate()).padStart(2, '0')
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const year = date.getFullYear()

  return `${day}/${month}/${year}`
}

export const formatCoord = (value?: number): string => {
  if (typeof value !== 'number' || Number.isNaN(value)) return '—'
  return value.toFixed(6)
}

export const formatMetric = (value?: number): string => {
  if (typeof value !== 'number' || Number.isNaN(value)) return '—'
  return value.toFixed(3)
}

export const getStatusBadgeColor = (status: ResourceStatus): string => {
  switch (status) {
    case 'Not Segmented':
      return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
    case 'Processing':
      return 'bg-orange-50 text-orange-700 dark:bg-orange-950 dark:text-orange-300'
    case 'Segmented':
      return 'bg-green-50 text-green-700 dark:bg-green-950 dark:text-green-300'
  }
}

export const getJobStatusBadgeColor = (status: JobStatus): string => {
  switch (status) {
    case 'Cancelling':
    case 'Queued':
      return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
    case 'Cancelled':
    case 'Failed':
      return 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300'
    case 'Completed':
      return 'bg-green-50 text-green-700 dark:bg-green-950 dark:text-green-300'
    case 'Running':
      return 'bg-orange-50 text-orange-700 dark:bg-orange-950 dark:text-orange-300'
  }
}
export const getClassColor = (className: string, colors?: Record<string, string>): string => {
  if (colors?.[className]) return colors[className]

  const normalizedName = className.toLowerCase()
  const mappedColor = CITYSCAPES_CLASS_COLORS[normalizedName]
  if (mappedColor) return mappedColor

  const classId = Number(normalizedName.match(/^class_(\d+)$/)?.[1])
  if (!Number.isInteger(classId) || classId < 0) return '#64748b'

  if (classId in CITYSCAPES_CLASS_IDS) {
    const classNameForId = Object.keys(CITYSCAPES_CLASS_IDS).find(
      (name) => CITYSCAPES_CLASS_IDS[name] === classId
    )
    if (classNameForId) return CITYSCAPES_CLASS_COLORS[classNameForId]
  }

  const channels = [37, 67, 97].map((multiplier) => ((classId * multiplier) % 256).toString(16).padStart(2, '0')
  )
  return `#${channels.join('')}`
}

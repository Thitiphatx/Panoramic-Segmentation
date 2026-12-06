export const CAMERAS = [
  { id: '00', label: 'Camera 00', subtitle: 'Perspective' },
  { id: '02', label: 'Camera 02', subtitle: 'Fisheye Left (Undistorted)' },
  { id: '03', label: 'Camera 03', subtitle: 'Fisheye Right (Undistorted)' },
] as const

export const PLAYBACK_RATES = [0.5, 1, 1.5, 2] as const

const CITYSCAPES_CLASS_IDS: Record<string, number> = {
  road: 0,
  sidewalk: 1,
  building: 2,
  wall: 3,
  fence: 4,
  pole: 5,
  'traffic light': 6,
  'traffic sign': 7,
  vegetation: 8,
  terrain: 9,
  sky: 10,
  person: 11,
  rider: 12,
  car: 13,
  truck: 14,
  bus: 15,
  train: 16,
  motorcycle: 17,
  bicycle: 18,
}

const CITYSCAPES_CLASS_COLORS: Record<string, string> = {
  road: '#804080',
  sidewalk: '#f423e8',
  building: '#464646',
  wall: '#66669c',
  fence: '#be9999',
  pole: '#999999',
  'traffic light': '#ffaa1e',
  'traffic sign': '#f0e600',
  vegetation: '#228b22',
  terrain: '#98fb98',
  sky: '#87ceeb',
  person: '#dc143c',
  rider: '#ff4500',
  car: '#00008e',
  truck: '#1e90ff',
  bus: '#006400',
  train: '#8b4513',
  motorcycle: '#9400d3',
  bicycle: '#ff1493',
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
      (name) => CITYSCAPES_CLASS_IDS[name] === classId,
    )
    if (classNameForId) return CITYSCAPES_CLASS_COLORS[classNameForId]
  }

  const channels = [37, 67, 97].map((multiplier) =>
    ((classId * multiplier) % 256).toString(16).padStart(2, '0'),
  )
  return `#${channels.join('')}`
}

interface IWebSocketHandlers {
  onOpen?: () => void
  onMessage: (event: MessageEvent<string>) => void
  onClose?: () => void
}

const buildWebSocketUrl = (path: string) => {
  const baseUrl = (import.meta.env.VITE_WS_BASE_URL || '/api').replace(/\/+$/, '')
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const fullPath = `${baseUrl}${normalizedPath}`

  if (fullPath.startsWith('/')) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${protocol}//${window.location.host}${fullPath}`
  }

  return fullPath
}

const connect = (
  path: string,
  handlers: IWebSocketHandlers,
  options: { reconnect?: boolean } = {},
) => {
  const url = buildWebSocketUrl(path)

  let socket: WebSocket | null = null
  let reconnectTimeoutId: number | undefined
  let connectionAttempts = 0
  let isDisposed = false

  const openConnection = () => {
    if (isDisposed) return

    const ws = new WebSocket(url)
    socket = ws

    ws.onopen = () => {
      if (isDisposed) {
        ws.close()
        return
      }
      connectionAttempts = 0
      handlers.onOpen?.()
    }

    ws.onmessage = (event) => {
      if (!isDisposed) handlers.onMessage(event)
    }

    ws.onclose = () => {
      handlers.onClose?.()
      if (isDisposed || options.reconnect === false) return

      const delay = Math.min(1000 * 2 ** connectionAttempts, 15000)
      connectionAttempts += 1
      reconnectTimeoutId = window.setTimeout(openConnection, delay)
    }
  }

  openConnection()

  return () => {
    isDisposed = true
    if (reconnectTimeoutId) window.clearTimeout(reconnectTimeoutId)
    if (socket?.readyState === WebSocket.OPEN) {
      socket.close()
    }
  }
}

export const websocketClient = { connect }
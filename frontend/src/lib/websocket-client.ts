import { apiClient } from './api-client'

interface IWebSocketHandlers {
  onOpen?: () => void
  onMessage: (event: MessageEvent<string>) => void
  onClose?: () => void
}

const getWebSocketUrl = (path: string) => {
  const baseUrl = apiClient.defaults.baseURL || `${window.location.origin}/api`
  const url = new URL(baseUrl, window.location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.pathname = `${url.pathname.replace(/\/$/, '')}/${path.replace(/^\//, '')}`
  return url.toString()
}

const connect = (path: string, handlers: IWebSocketHandlers, options: { reconnect?: boolean } = {}) => {
  let socket: WebSocket | null = null
  let reconnectTimeoutId: number | undefined
  let connectionAttempts = 0
  let isDisposed = false

  const openConnection = () => {
    if (isDisposed) return

    socket = new WebSocket(getWebSocketUrl(path))
    socket.onopen = () => {
      connectionAttempts = 0
      handlers.onOpen?.()
    }
    socket.onmessage = handlers.onMessage
    socket.onclose = () => {
      handlers.onClose?.()
      if (isDisposed || options.reconnect === false) return

      const delay = Math.min(1000 * 2 ** connectionAttempts, 15000)
      connectionAttempts += 1
      reconnectTimeoutId = window.setTimeout(openConnection, delay)
    }
    socket.onerror = () => socket?.close()
  }

  openConnection()
  return () => {
    isDisposed = true
    if (reconnectTimeoutId) window.clearTimeout(reconnectTimeoutId)
    socket?.close()
  }
}

export const websocketClient = { connect }

import axios from 'axios'
import { toast } from '@/lib/toast'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  headers: {
    Accept: 'application/json',
  },
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error)) {
      const body = error.response?.data as {
        error?: unknown
        message?: unknown
        detail?: unknown
      } | undefined
      const serverMessage = [body?.error, body?.message, body?.detail]
        .find((value): value is string => typeof value === 'string' && value.trim().length > 0)

      toast.error(
        'Request failed',
        serverMessage || (error.response
          ? `The server returned an error (${error.response.status}).`
          : 'Could not connect to the server. Check your connection and try again.'),
      )
    } else {
      toast.error('Request failed', error instanceof Error ? error.message : 'An unexpected error occurred.')
    }

    return Promise.reject(error)
  },
)

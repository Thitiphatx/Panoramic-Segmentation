export type ToastVariant = 'success' | 'error'

export type ToastMessage = {
  id: number
  title: string
  description?: string
  variant: ToastVariant
}

type ToastInput = Omit<ToastMessage, 'id'>

export const toastEventName = 'app-toast'
let nextToastId = 0

export const toast = {
  success: (title: string, description?: string) => publishToast({ title, description, variant: 'success' }),
  error: (title: string, description?: string) => publishToast({ title, description, variant: 'error' }),
}

function publishToast(message: ToastInput) {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new CustomEvent<ToastMessage>(toastEventName, {
    detail: { ...message, id: ++nextToastId },
  }))
}

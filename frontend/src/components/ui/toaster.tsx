import * as React from 'react'
import { CheckCircle2, CircleX, X } from 'lucide-react'
import { Toast as ToastPrimitive } from 'radix-ui'
import { toastEventName, type ToastMessage } from '@/lib/toast'

export const Toaster: React.FC = () => {
  const [messages, setMessages] = React.useState<ToastMessage[]>([])

  React.useEffect(() => {
    const handleToast = (event: Event) => {
      const message = (event as CustomEvent<ToastMessage>).detail
      setMessages((current) => [...current, message].slice(-5))
    }
    window.addEventListener(toastEventName, handleToast)
    return () => window.removeEventListener(toastEventName, handleToast)
  }, [])

  const dismiss = (id: number) => {
    setMessages((current) => current.filter((message) => message.id !== id))
  }

  return (
    <ToastPrimitive.Provider swipeDirection="right">
      {messages.map((message) => {
        const isError = message.variant === 'error'
        const Icon = isError ? CircleX : CheckCircle2
        return (
          <ToastPrimitive.Root
            className={`group pointer-events-auto relative flex w-full items-start gap-3 rounded-xl border bg-white p-4 pr-10 shadow-lg shadow-slate-900/10 outline-none data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:slide-in-from-top-2 data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=closed]:slide-out-to-right-2 ${
              isError ? 'border-rose-200' : 'border-emerald-200'
            }`}
            duration={5000}
            key={message.id}
            onOpenChange={(open) => {
              if (!open) dismiss(message.id)
            }}
            open
          >
            <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${isError ? 'text-rose-600' : 'text-emerald-600'}`} />
            <div className="min-w-0 flex-1">
              <ToastPrimitive.Title className="text-sm font-semibold text-slate-900">
                {message.title}
              </ToastPrimitive.Title>
              {message.description && (
                <ToastPrimitive.Description className="mt-1 text-xs leading-5 text-slate-600">
                  {message.description}
                </ToastPrimitive.Description>
              )}
            </div>
            <ToastPrimitive.Close
              aria-label="Dismiss notification"
              className="absolute right-2.5 top-2.5 inline-flex size-7 cursor-pointer items-center justify-center rounded-md text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-600"
            >
              <X aria-hidden="true" className="size-4" />
            </ToastPrimitive.Close>
          </ToastPrimitive.Root>
        )
      })}
      <ToastPrimitive.Viewport className="fixed right-4 top-4 z-[100] flex max-h-screen w-[calc(100vw-2rem)] flex-col gap-2 outline-none sm:right-6 sm:top-6 sm:w-[380px]" />
    </ToastPrimitive.Provider>
  )
}

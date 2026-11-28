import type React from 'react'
import { useCallback, useState } from 'react'
import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { apiClient } from '@/lib/api-client'
import type { ApiResponse } from '@/types/response'
import type { ISegmentModel } from '@/pages/home/interface'
import type { ISegmentRequestSheetProps } from '../interface'

const SegmentRequestSheet: React.FC<ISegmentRequestSheetProps> = ({
  sequenceId,
  isDisabled,
  onSegmentSubmitted,
}) => {
  const [isOpen, setIsOpen] = useState(false)
  const [models, setModels] = useState<ISegmentModel[]>([])
  const [selectedModelId, setSelectedModelId] = useState('')
  const [isLoadingModels, setIsLoadingModels] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const fetchModels = useCallback(async () => {
    setIsLoadingModels(true)
    setErrorMessage('')
    try {
      const { data } = await apiClient.get<ApiResponse<{ models: ISegmentModel[] }>>('/segment/models')
      if (data.success) {
        setModels(data.data.models)
        setSelectedModelId((currentModelId) => currentModelId || data.data.models[0]?.model_id || '')
      } else {
        setErrorMessage(data.error || 'Could not load segmentation models')
      }
    } catch {
      setErrorMessage('Could not load segmentation models. Check the API connection and try again.')
    } finally {
      setIsLoadingModels(false)
    }
  }, [])

  const handleOpenChange = useCallback((isNextOpen: boolean) => {
    setIsOpen(isNextOpen)
    if (isNextOpen) {
      setErrorMessage('')
      if (models.length === 0 && !isLoadingModels) {
        void fetchModels()
      }
    }
  }, [fetchModels, isLoadingModels, models.length])

  const handleSubmitSegment = useCallback(async () => {
    if (!selectedModelId || isSubmitting) {
      return
    }

    setIsSubmitting(true)
    setErrorMessage('')
    try {
      const { data } = await apiClient.post<ApiResponse<{ job_id: string }>>('/segment/segment', {
        model_id: selectedModelId,
        sequence_id: sequenceId,
      })
      if (!data.success) {
        setErrorMessage(data.error || 'Could not submit this sequence for segmentation')
        return
      }
      setIsOpen(false)
      onSegmentSubmitted()
    } catch {
      setErrorMessage('Could not submit this sequence. Check the API connection and try again.')
    } finally {
      setIsSubmitting(false)
    }
  }, [isSubmitting, onSegmentSubmitted, selectedModelId, sequenceId])

  return (
    <Sheet onOpenChange={handleOpenChange} open={isOpen}>
      <Button
        aria-label={`Segment sequence ${sequenceId}`}
        className="h-9 cursor-pointer bg-cyan-700 px-3 text-white hover:bg-cyan-800"
        disabled={isDisabled}
        onClick={() => handleOpenChange(true)}
        type="button"
      >
        Segment sequence
      </Button>
      <SheetContent className="p-0" side="right">
        <SheetHeader className="border-b border-slate-100 pr-12">
          <SheetTitle>Segment sequence</SheetTitle>
          <SheetDescription>
            Choose a model for {sequenceId}, then submit the request to start segmentation.
          </SheetDescription>
        </SheetHeader>
        <div className="space-y-2 px-4">
          <label className="block text-sm font-medium text-slate-700" htmlFor="segment-model">
            Segmentation model
          </label>
          <select
            className="h-10 w-full cursor-pointer rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 outline-none transition hover:border-slate-300 focus-visible:border-cyan-500 focus-visible:ring-4 focus-visible:ring-cyan-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400"
            disabled={isLoadingModels || models.length === 0 || isSubmitting}
            id="segment-model"
            onChange={(event) => setSelectedModelId(event.currentTarget.value)}
            value={selectedModelId}
          >
            {models.length === 0 && <option value="">{isLoadingModels ? 'Loading models…' : 'No models available'}</option>}
            {models.map((model) => (
              <option key={model.model_id} value={model.model_id}>{model.name}</option>
            ))}
          </select>
          {errorMessage && (
            <p aria-live="polite" className="text-sm text-rose-700" role="alert">{errorMessage}</p>
          )}
        </div>
        <SheetFooter className="border-t border-slate-100 sm:flex-row sm:justify-end">
          <SheetClose asChild>
            <Button className="cursor-pointer border-slate-200 text-slate-600 hover:bg-slate-50" disabled={isSubmitting} type="button" variant="outline">
              Cancel
            </Button>
          </SheetClose>
          <Button
            className="cursor-pointer bg-cyan-700 text-white hover:bg-cyan-800"
            disabled={isLoadingModels || models.length === 0 || !selectedModelId || isSubmitting}
            onClick={() => void handleSubmitSegment()}
            type="button"
          >
            {isSubmitting ? 'Submitting…' : 'Submit segment request'}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}

export default SegmentRequestSheet

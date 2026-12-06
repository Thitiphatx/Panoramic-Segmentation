import { apiClient } from '@/lib/api-client'
import type { ISegmentModel, JobType } from '@/types/job'
import type { ApiResponse } from '@/types/response'
import type { ISequence } from '@/types/sequence'

interface CreateJobRequest {
  job_type: JobType
  sequence_id?: string
  model_id?: string
}

export const sequenceApi = {
  list: async () => {
    const { data } = await apiClient.get<ApiResponse<ISequence[]>>('/sequence')
    return data
  },
  get: async (sequenceId: string) => {
    const { data } = await apiClient.get<ApiResponse<ISequence>>(
      `/sequence/${encodeURIComponent(sequenceId)}`,
    )
    return data
  },
}

export const segmentApi = {
  listModels: async () => {
    const { data } = await apiClient.get<ApiResponse<{ models: ISegmentModel[] }>>('/segment/models')
    return data
  },
}

export const jobApi = {
  create: async (payload: CreateJobRequest) => {
    const { data } = await apiClient.post<ApiResponse<{ job_id: string }>>('/job', payload)
    return data
  },
  cancel: async (jobId: string) => {
    await apiClient.delete(`/job/${encodeURIComponent(jobId)}`)
  },
}

import apiClient from './client';

export type JobStage = {
  key: string;
  label: string;
  state: 'pending' | 'active' | 'done' | 'failed';
};

export type JobResponse = {
  jobId: string;
  status: 'pending' | 'processing' | 'done' | 'failed';
  stage: 'queued' | 'parsing' | 'ai_extraction' | 'quoting' | 'finished';
  progressPct: number;
  progressLabel: string;
  stages: JobStage[];
  nextPollMs: number;
  canRetry: boolean;
  quote: null | {
    totalPrice: string;
    currency: string;
    leadTimeDays: number;
    breakdownLines: string[];
  };
  extraction: null | {
    status: string;
    material: string | null;
    toleranceMm: number | null;
    finish: string | null;
    deadline: string | null;
    urgency: string | null;
  };
  error: null | { code: string; message: string };
  silhouette?: null | {
    points: Array<{ x: number; y: number; segmento?: string }>;
    style?: {
      color_relleno?: string;
      color_linea?: string;
      grosor_linea?: number;
    };
  };
};

export type HealthResponse = {
  status: string;
};

export async function getHealth(): Promise<HealthResponse> {
  // /health/ is at the root, not under /api/
  const res = await apiClient.get<HealthResponse>('/health/', { baseURL: '/' });
  return res.data;
}

export async function createJob(payload: unknown): Promise<JobResponse> {
  const res = await apiClient.post<JobResponse>('/jobs/', { payload });
  return res.data;
}

export async function getJob(jobId: string): Promise<JobResponse> {
  const res = await apiClient.get<JobResponse>(`/jobs/${jobId}/`);
  return res.data;
}

export async function cancelJob(jobId: string): Promise<void> {
  await apiClient.delete(`/jobs/${jobId}/`);
}

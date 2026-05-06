import { http, HttpResponse } from 'msw';
import type { JobResponse } from '../api/jobs';

/**
 * Builds a MSW handler that responds to GET /api/jobs/:id/ with a sequence
 * of JobResponse payloads. Each call returns the next response in the
 * sequence; once exhausted, the last response is repeated indefinitely.
 *
 * The backend dictates the polling cadence by setting `nextPollMs` on each
 * response. The frontend hook (`useJobPolling`) reads that field and uses
 * it as the next `refetchInterval`. When the backend returns
 * `status: 'done' | 'failed'`, the hook stops polling.
 */
export function createJobSequenceHandler(
  jobId: string,
  responses: JobResponse[],
  callLog?: { count: number },
) {
  let index = 0;
  return http.get(`/api/jobs/${jobId}/`, () => {
    if (callLog) callLog.count += 1;
    const payload = responses[Math.min(index, responses.length - 1)];
    index += 1;
    return HttpResponse.json(payload);
  });
}

export function makeJobResponse(
  overrides: Partial<JobResponse> = {},
): JobResponse {
  return {
    jobId: 'job-int-1',
    status: 'processing',
    stage: 'parsing',
    progressPct: 0,
    progressLabel: 'parsing',
    stages: [],
    nextPollMs: 1000,
    canRetry: false,
    quote: null,
    extraction: null,
    error: null,
    ...overrides,
  };
}

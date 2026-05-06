import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactNode } from 'react';
import { useJobPolling } from '../useJobPolling';
import * as jobsApi from '../../api/jobs';
import type { JobResponse } from '../../api/jobs';

vi.mock('../../api/jobs', async () => {
  const actual = await vi.importActual<typeof import('../../api/jobs')>(
    '../../api/jobs',
  );
  return { ...actual, getJob: vi.fn() };
});

const getJobMock = jobsApi.getJob as unknown as ReturnType<typeof vi.fn>;

function makeJob(overrides: Partial<JobResponse> = {}): JobResponse {
  return {
    jobId: 'j1',
    status: 'processing',
    stage: 'parsing',
    progressPct: 25,
    progressLabel: 'parsing',
    stages: [],
    nextPollMs: 800,
    canRetry: false,
    quote: null,
    extraction: null,
    error: null,
    ...overrides,
  };
}

function wrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
}

describe('useJobPolling', () => {
  beforeEach(() => {
    getJobMock.mockReset();
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  test('jobId null → query disabled', async () => {
    const { result } = renderHook(() => useJobPolling(null), {
      wrapper: wrapper(),
    });
    expect(result.current.fetchStatus).toBe('idle');
    expect(getJobMock).not.toHaveBeenCalled();
  });

  test('jobId presente → llama getJob', async () => {
    getJobMock.mockResolvedValue(makeJob());
    const { result } = renderHook(() => useJobPolling('j1'), {
      wrapper: wrapper(),
    });
    await waitFor(() => expect(result.current.data).toBeDefined());
    expect(getJobMock).toHaveBeenCalledWith('j1');
  });

  test('refetchInterval usa data.nextPollMs y vuelve a hacer polling', async () => {
    getJobMock
      .mockResolvedValueOnce(makeJob({ nextPollMs: 600, progressPct: 10 }))
      .mockResolvedValueOnce(makeJob({ nextPollMs: 600, progressPct: 50 }));
    const { result } = renderHook(() => useJobPolling('j1'), {
      wrapper: wrapper(),
    });
    await waitFor(() => expect(result.current.data?.progressPct).toBe(10));
    await vi.advanceTimersByTimeAsync(700);
    await waitFor(() => expect(getJobMock).toHaveBeenCalledTimes(2));
  });

  test('cuando status === "done" deja de hacer polling', async () => {
    getJobMock.mockResolvedValue(
      makeJob({ status: 'done', nextPollMs: 200, progressPct: 100 }),
    );
    const { result } = renderHook(() => useJobPolling('j1'), {
      wrapper: wrapper(),
    });
    await waitFor(() => expect(result.current.data?.status).toBe('done'));
    const callsAfterDone = getJobMock.mock.calls.length;
    await vi.advanceTimersByTimeAsync(2000);
    expect(getJobMock.mock.calls.length).toBe(callsAfterDone);
  });

  test('error de red expone error', async () => {
    getJobMock.mockRejectedValue(new Error('network down'));
    const { result } = renderHook(() => useJobPolling('j1'), {
      wrapper: wrapper(),
    });
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
    expect((result.current.error as Error).message).toMatch(/network down/);
  });
});

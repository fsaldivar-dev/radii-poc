import { describe, test, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import App from '../App';
import * as jobsApi from '../api/jobs';
import type { JobResponse } from '../api/jobs';

vi.mock('../api/jobs', async () => {
  const actual = await vi.importActual<typeof import('../api/jobs')>('../api/jobs');
  return {
    ...actual,
    createJob: vi.fn(),
    getJob: vi.fn(),
    cancelJob: vi.fn(),
  };
});

const createJobMock = jobsApi.createJob as unknown as ReturnType<typeof vi.fn>;
const getJobMock = jobsApi.getJob as unknown as ReturnType<typeof vi.fn>;
const cancelJobMock = jobsApi.cancelJob as unknown as ReturnType<typeof vi.fn>;

function makeJob(overrides: Partial<JobResponse> = {}): JobResponse {
  return {
    jobId: 'j1',
    status: 'processing',
    stage: 'parsing',
    progressPct: 10,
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

function makeJsonFile(content: unknown, name = 'order.json'): File {
  return new File([JSON.stringify(content)], name, { type: 'application/json' });
}

describe('App integración', () => {
  beforeEach(() => {
    createJobMock.mockReset();
    getJobMock.mockReset();
    cancelJobMock.mockReset();
  });

  test('App renders', () => {
    render(<App />);
    expect(screen.getByText(/Radii POC/i)).toBeInTheDocument();
  });

  test('retry tras failed dispara nuevo POST con mismo payload', async () => {
    const payload = { part: 'P1' };
    createJobMock
      .mockResolvedValueOnce({ jobId: 'j1' })
      .mockResolvedValueOnce({ jobId: 'j2' });
    getJobMock.mockResolvedValue(
      makeJob({
        jobId: 'j1',
        status: 'failed',
        canRetry: true,
        error: { code: 'ERR', message: 'Boom' },
      }),
    );

    render(<App />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile(payload)] } });

    await waitFor(() => expect(createJobMock).toHaveBeenCalledTimes(1));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Reintentar/i })).toBeInTheDocument(),
    );

    fireEvent.click(screen.getByRole('button', { name: /Reintentar/i }));

    await waitFor(() => expect(createJobMock).toHaveBeenCalledTimes(2));
    expect(createJobMock).toHaveBeenLastCalledWith(payload);
  });

  test('cancel dispara DELETE y limpia el estado del job', async () => {
    createJobMock.mockResolvedValueOnce({ jobId: 'j1' });
    getJobMock.mockResolvedValue(makeJob({ status: 'processing' }));
    cancelJobMock.mockResolvedValueOnce(undefined);

    render(<App />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile({ a: 1 })] } });

    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Cancelar/i })).toBeInTheDocument(),
    );

    fireEvent.click(screen.getByRole('button', { name: /Cancelar/i }));

    await waitFor(() => expect(cancelJobMock).toHaveBeenCalledWith('j1'));
    // estado idle → uploader visible de nuevo, JobProgress oculto
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: /Cancelar/i })).not.toBeInTheDocument(),
    );
    expect(screen.getByTestId('file-input')).toBeInTheDocument();
  });

  test('error de red en polling muestra banner global', async () => {
    createJobMock.mockResolvedValueOnce({ jobId: 'j1' });
    getJobMock.mockRejectedValue(new Error('network down'));

    render(<App />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile({ a: 1 })] } });

    await waitFor(() =>
      expect(screen.getByTestId('network-error-banner')).toBeInTheDocument(),
    );
    expect(screen.getByTestId('network-error-banner')).toHaveTextContent(/network down/);
  });
});

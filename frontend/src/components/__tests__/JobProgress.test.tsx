import { describe, test, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import JobProgress from '../JobProgress';
import type { JobResponse } from '../../api/jobs';

function makeJob(overrides: Partial<JobResponse> = {}): JobResponse {
  return {
    jobId: 'j1',
    status: 'processing',
    stage: 'parsing',
    progressPct: 40,
    progressLabel: 'Procesando',
    stages: [
      { key: 'parsing', label: 'Parseo', state: 'done' },
      { key: 'ai_extraction', label: 'Extracción IA', state: 'active' },
      { key: 'quoting', label: 'Cotización', state: 'pending' },
    ],
    nextPollMs: 1000,
    canRetry: false,
    quote: null,
    extraction: null,
    error: null,
    ...overrides,
  };
}

describe('JobProgress', () => {
  test('renderiza los 3 stages con sus labels', () => {
    render(<JobProgress data={makeJob()} />);
    expect(screen.getByText('Parseo')).toBeInTheDocument();
    expect(screen.getByText('Extracción IA')).toBeInTheDocument();
    expect(screen.getByText('Cotización')).toBeInTheDocument();
  });

  test('stage activo se muestra con aria-current="step"', () => {
    render(<JobProgress data={makeJob()} />);
    const active = screen.getByText('Extracción IA').closest('li');
    expect(active).toHaveAttribute('aria-current', 'step');
    const done = screen.getByText('Parseo').closest('li');
    expect(done).not.toHaveAttribute('aria-current');
  });

  test('stage done renderiza icono check', () => {
    render(<JobProgress data={makeJob()} />);
    expect(screen.getByTestId('check-parsing')).toBeInTheDocument();
    expect(screen.queryByTestId('check-quoting')).not.toBeInTheDocument();
  });

  test('progressbar refleja progressPct', () => {
    render(<JobProgress data={makeJob({ progressPct: 73 })} />);
    const bar = screen.getByRole('progressbar');
    expect(bar).toHaveAttribute('aria-valuenow', '73');
  });

  test('botón cancelar aparece cuando status=processing y dispara callback con jobId', () => {
    const onCancel = vi.fn();
    render(<JobProgress data={makeJob({ status: 'processing' })} onCancel={onCancel} />);
    const btn = screen.getByRole('button', { name: /Cancelar/i });
    fireEvent.click(btn);
    expect(onCancel).toHaveBeenCalledWith('j1');
  });

  test('botón cancelar también aparece cuando status=pending', () => {
    const onCancel = vi.fn();
    render(<JobProgress data={makeJob({ status: 'pending' })} onCancel={onCancel} />);
    expect(screen.getByRole('button', { name: /Cancelar/i })).toBeInTheDocument();
  });

  test('botón cancelar NO aparece cuando status=done', () => {
    const onCancel = vi.fn();
    render(<JobProgress data={makeJob({ status: 'done' })} onCancel={onCancel} />);
    expect(screen.queryByRole('button', { name: /Cancelar/i })).not.toBeInTheDocument();
  });

  test('botón cancelar NO aparece cuando status=failed', () => {
    const onCancel = vi.fn();
    render(
      <JobProgress
        data={makeJob({ status: 'failed', error: { code: 'X', message: 'x' } })}
        onCancel={onCancel}
      />,
    );
    expect(screen.queryByRole('button', { name: /Cancelar/i })).not.toBeInTheDocument();
  });

  test('estado failed muestra error y botón retry', () => {
    const onRetry = vi.fn();
    render(
      <JobProgress
        data={makeJob({
          status: 'failed',
          canRetry: true,
          error: { code: 'ERR', message: 'Algo se rompió' },
        })}
        onRetry={onRetry}
      />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/Algo se rompió/);
    const btn = screen.getByRole('button', { name: /Reintentar/i });
    fireEvent.click(btn);
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

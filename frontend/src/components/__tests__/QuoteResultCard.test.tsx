import { describe, test, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import QuoteResultCard from '../QuoteResultCard';
import type { JobResponse } from '../../api/jobs';

function makeJob(overrides: Partial<JobResponse> = {}): JobResponse {
  return {
    jobId: 'j1',
    status: 'done',
    stage: 'finished',
    progressPct: 100,
    progressLabel: 'Listo',
    stages: [],
    nextPollMs: 0,
    canRetry: false,
    quote: {
      totalPrice: '$1,234.56',
      currency: 'USD',
      leadTimeDays: 7,
      breakdownLines: ['Material: $500.00', 'Mecanizado: $600.00', 'Acabado: $134.56'],
    },
    extraction: {
      status: 'ok',
      material: 'Aluminio 6061',
      toleranceMm: 0.05,
      finish: 'Anodizado negro',
      deadline: '2026-06-01',
      urgency: 'normal',
    },
    error: null,
    ...overrides,
  };
}

describe('QuoteResultCard', () => {
  test('no renderiza nada cuando status !== "done"', () => {
    const { container } = render(
      <QuoteResultCard data={makeJob({ status: 'processing' })} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  test('done con quote y extraction.ok muestra todos los campos', () => {
    render(<QuoteResultCard data={makeJob()} />);
    // total como heading
    const heading = screen.getByRole('heading', { name: /\$1,234\.56/ });
    expect(heading).toBeInTheDocument();
    // lead time
    expect(screen.getByText(/7/)).toBeInTheDocument();
    expect(screen.getByText(/d[ií]as/i)).toBeInTheDocument();
    // extraction fields
    expect(screen.getByText(/Aluminio 6061/)).toBeInTheDocument();
    expect(screen.getByText(/0\.05/)).toBeInTheDocument();
    expect(screen.getByText(/Anodizado negro/)).toBeInTheDocument();
    expect(screen.getByText(/2026-06-01/)).toBeInTheDocument();
    expect(screen.getByText(/normal/)).toBeInTheDocument();
  });

  test('breakdownLines aparece como list items', () => {
    render(<QuoteResultCard data={makeJob()} />);
    const items = screen.getAllByRole('listitem');
    const texts = items.map((li) => li.textContent);
    expect(texts).toEqual(
      expect.arrayContaining([
        'Material: $500.00',
        'Mecanizado: $600.00',
        'Acabado: $134.56',
      ]),
    );
  });

  test('extraction.status="unavailable" muestra banner amarillo (role alert)', () => {
    render(
      <QuoteResultCard
        data={makeJob({
          extraction: {
            status: 'unavailable',
            material: null,
            toleranceMm: null,
            finish: null,
            deadline: null,
            urgency: null,
          },
        })}
      />,
    );
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent(/IA no disponible/i);
    expect(alert).toHaveAttribute('data-variant', 'warning');
  });

  test('extraction.status="skipped" muestra banner gris', () => {
    render(
      <QuoteResultCard
        data={makeJob({
          extraction: {
            status: 'skipped',
            material: null,
            toleranceMm: null,
            finish: null,
            deadline: null,
            urgency: null,
          },
        })}
      />,
    );
    const banner = screen.getByText(/extracci[oó]n omitida/i);
    expect(banner).toBeInTheDocument();
    const wrapper = banner.closest('[data-variant]');
    expect(wrapper).toHaveAttribute('data-variant', 'muted');
  });

  test('campos null en extraction.ok se muestran como "—"', () => {
    render(
      <QuoteResultCard
        data={makeJob({
          extraction: {
            status: 'ok',
            material: null,
            toleranceMm: null,
            finish: null,
            deadline: null,
            urgency: null,
          },
        })}
      />,
    );
    const dashes = screen.getAllByText('—');
    expect(dashes.length).toBeGreaterThanOrEqual(5);
  });
});

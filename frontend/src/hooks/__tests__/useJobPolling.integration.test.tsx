import { describe, test, expect, beforeAll, afterAll, afterEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactNode } from 'react';
import { setupServer } from 'msw/node';
import { useJobPolling } from '../useJobPolling';
import {
  createJobSequenceHandler,
  makeJobResponse,
} from '../../test/msw-handlers';

/**
 * Integration test for adaptive polling.
 *
 * Cómo el backend controla la cadencia:
 *   El endpoint `GET /api/jobs/:id/` devuelve, en cada respuesta, el campo
 *   `nextPollMs`. El hook `useJobPolling` lo lee y configura
 *   `refetchInterval` con ese valor para el próximo polling. Así, el
 *   backend acelera (valores más bajos) o desacelera (valores más altos)
 *   la cadencia desde el lado servidor sin que el cliente conozca la
 *   lógica del stage. Cuando `status` pasa a `done` o `failed`, el hook
 *   detiene el polling (refetchInterval=false).
 *
 * Para mantener el test rápido y estable, usamos timers reales y delays
 * cortos (50ms / 100ms) en los `nextPollMs` mockeados.
 */

const JOB_ID = 'job-int-1';

// Configurable. We use small intervals to keep the test fast.
const FAST = 50;
const SLOW = 100;

const callLog = { count: 0 };

const server = setupServer(
  createJobSequenceHandler(
    JOB_ID,
    [
      makeJobResponse({
        status: 'processing',
        progressPct: 10,
        nextPollMs: FAST,
      }),
      makeJobResponse({
        status: 'processing',
        progressPct: 50,
        nextPollMs: SLOW,
      }),
      makeJobResponse({
        status: 'done',
        progressPct: 100,
        nextPollMs: 0,
      }),
    ],
    callLog,
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => {
  server.resetHandlers();
  callLog.count = 0;
});
afterAll(() => server.close());

function wrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
}

describe('useJobPolling integration with MSW', () => {
  test('respeta nextPollMs en secuencia y detiene polling al recibir done', async () => {
    // Re-register handler to reset its internal index for this test.
    server.use(
      createJobSequenceHandler(
        JOB_ID,
        [
          makeJobResponse({
            status: 'processing',
            progressPct: 10,
            nextPollMs: FAST,
          }),
          makeJobResponse({
            status: 'processing',
            progressPct: 50,
            nextPollMs: SLOW,
          }),
          makeJobResponse({
            status: 'done',
            progressPct: 100,
            nextPollMs: 0,
          }),
        ],
        callLog,
      ),
    );

    const { result } = renderHook(() => useJobPolling(JOB_ID), {
      wrapper: wrapper(),
    });

    // 1st response: processing, nextPollMs=FAST
    await waitFor(() => expect(result.current.data?.progressPct).toBe(10));
    expect(result.current.data?.nextPollMs).toBe(FAST);

    // 2nd response should arrive after ~FAST ms.
    await waitFor(
      () => expect(result.current.data?.progressPct).toBe(50),
      { timeout: 1000 },
    );
    expect(result.current.data?.nextPollMs).toBe(SLOW);

    // 3rd response: done, polling debe detenerse.
    await waitFor(
      () => expect(result.current.data?.status).toBe('done'),
      { timeout: 1000 },
    );

    const callsAfterDone = callLog.count;

    // Esperamos bastante más que SLOW para confirmar que no hay más fetches.
    await new Promise((r) => setTimeout(r, SLOW * 4));

    expect(callLog.count).toBe(callsAfterDone);
    expect(callsAfterDone).toBe(3);
  });
});

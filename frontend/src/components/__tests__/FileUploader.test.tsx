import { describe, test, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import FileUploader from '../FileUploader';
import * as jobsApi from '../../api/jobs';

vi.mock('../../api/jobs', async () => {
  const actual = await vi.importActual<typeof import('../../api/jobs')>(
    '../../api/jobs',
  );
  return {
    ...actual,
    createJob: vi.fn(),
  };
});

const createJobMock = jobsApi.createJob as unknown as ReturnType<typeof vi.fn>;

function makeJsonFile(content: unknown, name = 'order.json'): File {
  const text = typeof content === 'string' ? content : JSON.stringify(content);
  return new File([text], name, { type: 'application/json' });
}

describe('FileUploader', () => {
  beforeEach(() => {
    createJobMock.mockReset();
  });

  test('muestra el texto de drop por defecto', () => {
    render(<FileUploader onJobCreated={vi.fn()} />);
    expect(screen.getByText(/Arrastra tu archivo JSON aquí/i)).toBeInTheDocument();
  });

  test('seleccionar archivo dispara createJob con el payload parseado', async () => {
    createJobMock.mockResolvedValueOnce({ jobId: 'abc' });
    const onJobCreated = vi.fn();
    render(<FileUploader onJobCreated={onJobCreated} />);
    const file = makeJsonFile({ part: 'X' });
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [file] } });
    await waitFor(() => expect(createJobMock).toHaveBeenCalledTimes(1));
    expect(createJobMock).toHaveBeenCalledWith({ part: 'X' });
  });

  test('respuesta 202 → llama onJobCreated(jobId)', async () => {
    createJobMock.mockResolvedValueOnce({ jobId: 'job-123' });
    const onJobCreated = vi.fn();
    render(<FileUploader onJobCreated={onJobCreated} />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile({ a: 1 })] } });
    await waitFor(() => expect(onJobCreated).toHaveBeenCalledWith('job-123', { a: 1 }));
  });

  test('error con envelope { error.message } se muestra', async () => {
    const err = Object.assign(new Error('req failed'), {
      isAxiosError: true,
      response: { data: { error: { code: 'BAD', message: 'Payload inválido' } } },
    });
    createJobMock.mockRejectedValueOnce(err);
    render(<FileUploader onJobCreated={vi.fn()} />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile({ a: 1 })] } });
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(/Payload inválido/i),
    );
  });

  test('muestra estado loading mientras sube', async () => {
    let resolveFn: (v: unknown) => void = () => {};
    createJobMock.mockImplementationOnce(
      () => new Promise((r) => (resolveFn = r)),
    );
    render(<FileUploader onJobCreated={vi.fn()} />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [makeJsonFile({ a: 1 })] } });
    await waitFor(() => expect(screen.getByRole('status')).toBeInTheDocument());
    resolveFn({ jobId: 'x' });
  });

  test('rechaza archivos que no son .json', async () => {
    render(<FileUploader onJobCreated={vi.fn()} />);
    const input = screen.getByTestId('file-input') as HTMLInputElement;
    const txt = new File(['hola'], 'notes.txt', { type: 'text/plain' });
    fireEvent.change(input, { target: { files: [txt] } });
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(/\.json/i),
    );
    expect(createJobMock).not.toHaveBeenCalled();
  });
});

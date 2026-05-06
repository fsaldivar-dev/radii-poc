import { useState, useRef, ChangeEvent, DragEvent } from 'react';
import axios from 'axios';
import { motion } from 'framer-motion';
import { Upload, FileJson, Loader2, AlertCircle } from 'lucide-react';
import { createJob } from '../api/jobs';
import { Alert, AlertDescription } from './ui/alert';

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024; // 5 MB

function readAsText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result ?? ''));
    reader.onerror = () => reject(reader.error ?? new Error('read error'));
    reader.readAsText(file);
  });
}

type Props = {
  onJobCreated: (jobId: string, payload: unknown) => void;
};

export default function FileUploader({ onJobCreated }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [fileName, setFileName] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function handleFile(file: File) {
    setError(null);
    setFileName(file.name);
    if (!file.name.toLowerCase().endsWith('.json')) {
      setError('Solo se permiten archivos .json');
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setError('Archivo demasiado grande (máx 5 MB)');
      return;
    }
    let text: string;
    try {
      text = await readAsText(file);
    } catch {
      setError('No se pudo leer el archivo');
      return;
    }
    let payload: unknown;
    try {
      payload = JSON.parse(text);
    } catch {
      setError('JSON inválido');
      return;
    }
    setLoading(true);
    try {
      const res = await createJob(payload);
      onJobCreated(res.jobId, payload);
    } catch (err: unknown) {
      let msg = 'Error al subir el archivo';
      if (axios.isAxiosError(err)) {
        const data = err.response?.data as { error?: { message?: string } } | undefined;
        if (data?.error?.message) msg = data.error.message;
      } else if (err instanceof Error && err.message) {
        msg = err.message;
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  function onChange(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (f) void handleFile(f);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    const f = e.dataTransfer.files?.[0];
    if (f) void handleFile(f);
  }

  function onDragOver(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(true);
  }

  function onDragLeave(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
  }

  return (
    <div className="w-full max-w-3xl mx-auto">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: 'easeOut' }}
      >
        <div
          role="button"
          tabIndex={0}
          onClick={() => inputRef.current?.click()}
          onDrop={onDrop}
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          aria-label="Zona de carga de archivo JSON"
          className={`
            relative cursor-pointer overflow-hidden rounded-3xl
            min-h-[320px] flex flex-col items-center justify-center
            p-12 text-center transition-all duration-300
            ${
              dragActive
                ? 'bg-cyan-400/[0.05] glow-cyan scale-[1.01] border-2 border-cyan-400/60'
                : 'border-2 border-dashed border-white/15 bg-white/[0.02] hover:border-cyan-400/40 hover:bg-white/[0.04]'
            }
          `}
        >
          <div className="pointer-events-none absolute inset-4">
            {(['tl', 'tr', 'bl', 'br'] as const).map((corner) => {
              const styles: Record<string, string> = {
                tl: 'top-0 left-0 border-t-2 border-l-2 rounded-tl-xl',
                tr: 'top-0 right-0 border-t-2 border-r-2 rounded-tr-xl',
                bl: 'bottom-0 left-0 border-b-2 border-l-2 rounded-bl-xl',
                br: 'bottom-0 right-0 border-b-2 border-r-2 rounded-br-xl',
              };
              return (
                <span
                  key={corner}
                  className={`absolute h-6 w-6 transition-all duration-500 ${styles[corner]} ${
                    dragActive ? 'border-cyan-400 opacity-100' : 'border-white/10 opacity-50'
                  }`}
                />
              );
            })}
          </div>

          <motion.div
            animate={{ y: dragActive ? -4 : 0, scale: dragActive ? 1.05 : 1 }}
            transition={{ type: 'spring', stiffness: 300 }}
            className="relative mb-5"
          >
            <div className="absolute inset-0 bg-gradient-to-br from-cyan-400 to-violet-500 blur-2xl opacity-40" />
            <div className="relative h-16 w-16 rounded-2xl bg-gradient-to-br from-cyan-400/20 to-violet-500/20 border border-white/10 flex items-center justify-center backdrop-blur-xl">
              {loading ? (
                <Loader2 className="h-7 w-7 text-cyan-300 animate-spin" />
              ) : fileName && !error ? (
                <FileJson className="h-7 w-7 text-cyan-300" />
              ) : (
                <Upload className="h-7 w-7 text-cyan-300" />
              )}
            </div>
          </motion.div>

          <p className="text-2xl font-semibold mb-2 text-zinc-100">
            {loading
              ? 'Procesando…'
              : dragActive
                ? 'Suelta para cotizar'
                : 'Arrastra tu archivo JSON aquí'}
          </p>
          <p className="text-sm text-zinc-500 max-w-md">
            o haz click para seleccionarlo. Aceptamos .json hasta 5&nbsp;MB con geometría 2D y notas del cliente.
          </p>

          {fileName && !error && !loading && (
            <p className="mt-4 text-xs font-mono text-cyan-400">{fileName}</p>
          )}

          <input
            ref={inputRef}
            type="file"
            accept=".json,application/json"
            aria-label="Seleccionar archivo JSON"
            onChange={onChange}
            data-testid="file-input"
            className="sr-only"
          />
        </div>
      </motion.div>

      {loading && (
        <p role="status" className="mt-4 text-center text-sm text-cyan-300 font-mono">
          Subiendo...
        </p>
      )}

      {error && (
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} className="mt-4">
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        </motion.div>
      )}

      <div className="mt-8 grid grid-cols-3 gap-3">
        {[
          ['Parseo', 'Geometría 2D'],
          ['IA', 'Extracción de specs'],
          ['Cotización', 'Precio y entrega'],
        ].map(([title, sub]) => (
          <div
            key={title}
            className="rounded-xl glass p-4 text-center hover:border-cyan-400/20 transition-colors"
          >
            <div className="text-[10px] font-mono uppercase tracking-widest text-cyan-400/80 mb-1">
              {title}
            </div>
            <div className="text-xs text-zinc-400">{sub}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

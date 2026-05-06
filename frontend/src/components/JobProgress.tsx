import { motion, AnimatePresence } from 'framer-motion';
import { Loader2, Check, Circle, X, AlertCircle } from 'lucide-react';
import type { JobResponse } from '../api/jobs';
import { Card, CardContent } from './ui/card';
import { Progress } from './ui/progress';
import { Button } from './ui/button';
import { Badge } from './ui/badge';

type Props = {
  data: JobResponse;
  onRetry?: () => void;
  onCancel?: (jobId: string) => void;
};

const STAGE_SUBLABELS: Record<string, string> = {
  parsing: 'Procesando puntos de la silueta…',
  ai_extraction: 'Extrayendo material, tolerancia y plazo de entrega…',
  quoting: 'Calculando costo y tiempo de entrega…',
};

export default function JobProgress({ data, onRetry, onCancel }: Props) {
  const pct = Math.max(0, Math.min(100, data.progressPct));
  const isInFlight = data.status === 'pending' || data.status === 'processing';

  return (
    <section aria-label="Progreso del trabajo">
      <Card>
        <CardContent className="p-6 pt-6 space-y-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-zinc-500">
                Estado del trabajo
              </div>
              <div className="mt-1 text-xl font-semibold capitalize text-zinc-100">
                {data.progressLabel || data.status}
              </div>
              <div className="mt-1 text-xs text-zinc-500 font-mono">
                ID: {data.jobId.slice(0, 8)}
              </div>
            </div>
            <Badge
              variant={
                data.status === 'failed'
                  ? 'rose'
                  : data.status === 'done'
                    ? 'green'
                    : 'cyan'
              }
            >
              {data.status}
            </Badge>
          </div>

          <div>
            <div className="flex items-center justify-between mb-2 text-xs font-mono">
              <span className="text-zinc-500 uppercase tracking-widest">Progreso</span>
              <span className="text-cyan-300 tabular-nums">{pct}%</span>
            </div>
            <Progress
              value={pct}
              shimmer={isInFlight}
              aria-valuenow={pct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={data.progressLabel}
            />
            <div data-testid="progress-fill" style={{ width: `${pct}%` }} className="hidden" />
          </div>

          <ol className="space-y-2 list-none p-0 m-0">
            <AnimatePresence initial={false}>
              {data.stages.map((s) => {
                const isActive = s.state === 'active';
                const isDone = s.state === 'done';
                const isFailed = s.state === 'failed';
                const isPending = s.state === 'pending';
                return (
                  <motion.li
                    key={s.key}
                    layout
                    initial={{ opacity: 0, x: -8 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.25 }}
                    aria-current={isActive ? 'step' : undefined}
                    data-state={s.state}
                    className={`relative flex items-center gap-3 rounded-xl border p-3 transition-all ${
                      isActive
                        ? 'border-cyan-400/40 bg-cyan-400/[0.04] shadow-[0_0_20px_-8px_rgba(34,211,238,0.5)]'
                        : isDone
                          ? 'border-emerald-400/20 bg-emerald-400/[0.03]'
                          : isFailed
                            ? 'border-rose-500/40 bg-rose-500/[0.05]'
                            : 'border-white/5 bg-white/[0.02]'
                    }`}
                  >
                    <div className="shrink-0">
                      {isDone && (
                        <div className="h-7 w-7 rounded-full bg-emerald-400/15 flex items-center justify-center">
                          <Check
                            className="h-4 w-4 text-emerald-400"
                            strokeWidth={3}
                            aria-label="completado"
                            data-testid={`check-${s.key}`}
                          />
                        </div>
                      )}
                      {isActive && (
                        <div className="h-7 w-7 rounded-full bg-cyan-400/15 flex items-center justify-center">
                          <Loader2 className="h-4 w-4 text-cyan-300 animate-spin" />
                        </div>
                      )}
                      {isFailed && (
                        <div className="h-7 w-7 rounded-full bg-rose-500/20 flex items-center justify-center">
                          <X
                            className="h-4 w-4 text-rose-400"
                            strokeWidth={3}
                            aria-label="fallido"
                            data-testid={`fail-${s.key}`}
                          />
                        </div>
                      )}
                      {isPending && (
                        <div className="h-7 w-7 rounded-full bg-white/5 flex items-center justify-center">
                          <Circle className="h-3 w-3 text-zinc-600" />
                        </div>
                      )}
                    </div>
                    <div className="flex-1 min-w-0">
                      <span
                        className={`text-sm font-medium ${
                          isActive
                            ? 'text-cyan-100'
                            : isDone
                              ? 'text-zinc-300'
                              : isFailed
                                ? 'text-rose-200'
                                : 'text-zinc-500'
                        }`}
                      >
                        {s.label}
                      </span>
                      {isActive && STAGE_SUBLABELS[s.key] && (
                        <div className="text-[11px] text-zinc-500 mt-0.5 font-mono">
                          {STAGE_SUBLABELS[s.key]}
                        </div>
                      )}
                    </div>
                  </motion.li>
                );
              })}
            </AnimatePresence>
          </ol>

          {isInFlight && onCancel && (
            <Button type="button" variant="outline" onClick={() => onCancel(data.jobId)} className="w-full">
              Cancelar
            </Button>
          )}

          {data.status === 'failed' && (
            <div role="alert" className="space-y-3">
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 flex items-start gap-3 text-sm text-rose-200">
                <AlertCircle className="h-4 w-4 text-rose-400 mt-0.5 shrink-0" />
                <p>{data.error?.message ?? 'El trabajo falló'}</p>
              </div>
              {data.canRetry && (
                <Button type="button" onClick={onRetry} className="w-full">
                  Reintentar
                </Button>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  );
}

import { useState } from 'react';
import { motion } from 'framer-motion';
import { ChevronDown, Clock, Sparkles, Zap } from 'lucide-react';
import type { JobResponse } from '../api/jobs';
import { Card, CardContent } from './ui/card';
import { Badge } from './ui/badge';

type Props = {
  data: JobResponse;
};

function fmt(v: string | number | null | undefined): string {
  if (v === null || v === undefined || v === '') return '—';
  return String(v);
}

const URGENCY_VARIANT: Record<string, 'cyan' | 'amber' | 'rose' | 'green'> = {
  alta: 'rose',
  high: 'rose',
  urgent: 'rose',
  media: 'amber',
  medium: 'amber',
  baja: 'green',
  low: 'green',
  normal: 'cyan',
};

export default function QuoteResultCard({ data }: Props) {
  const [breakdownOpen, setBreakdownOpen] = useState(true);
  if (data.status !== 'done') return null;

  const { quote, extraction } = data;

  return (
    <motion.section
      initial={{ opacity: 0, y: 24, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
      aria-label="Resultado de cotización"
    >
      <Card className="relative">
        <div className="absolute inset-0 bg-gradient-to-br from-cyan-400/[0.04] via-transparent to-violet-500/[0.04] pointer-events-none" />
        <CardContent className="relative p-6 space-y-6">
          {quote && (
            <>
              <div>
                <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-widest text-zinc-500 mb-2">
                  <Sparkles className="h-3 w-3 text-cyan-400" />
                  Cotización lista
                </div>
                <motion.h2
                  initial={{ opacity: 0, scale: 0.92 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: 0.2, type: 'spring', stiffness: 200 }}
                  className="text-5xl md:text-6xl font-bold tracking-tight tabular-nums text-gradient-radii leading-none"
                >
                  {quote.totalPrice}
                </motion.h2>
                <div className="mt-3 flex items-center gap-3 text-sm">
                  <div className="flex items-center gap-1.5 text-zinc-400">
                    <Clock className="h-3.5 w-3.5" />
                    <span>
                      Tiempo de entrega:{' '}
                      <strong className="text-zinc-100 tabular-nums">{quote.leadTimeDays}</strong>{' '}
                      días
                    </span>
                  </div>
                </div>
              </div>

              <div>
                <button
                  type="button"
                  onClick={() => setBreakdownOpen((v) => !v)}
                  className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-widest text-zinc-500 hover:text-cyan-400 transition-colors mb-3"
                >
                  Desglose
                  <ChevronDown
                    className={`h-3 w-3 transition-transform ${breakdownOpen ? 'rotate-0' : '-rotate-90'}`}
                  />
                </button>
                {breakdownOpen && (
                  <ul className="space-y-1.5 list-none p-0 m-0">
                    {quote.breakdownLines.map((line, i) => (
                      <li
                        key={i}
                        className="flex items-center justify-between rounded-lg bg-white/[0.02] border border-white/5 px-3 py-2 text-sm font-mono text-zinc-300"
                      >
                        <span>{line}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}

          {extraction?.status === 'unavailable' && (
            <div
              role="alert"
              data-variant="warning"
              className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200"
            >
              IA no disponible — cotización con valores por defecto
            </div>
          )}

          {extraction?.status === 'skipped' && (
            <div
              data-variant="muted"
              className="rounded-xl border border-white/5 bg-white/[0.03] px-4 py-3 text-sm text-zinc-400"
            >
              Sin notas del cliente — extracción omitida
            </div>
          )}

          {extraction?.status === 'ok' && (
            <div>
              <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-widest text-zinc-500 mb-3">
                <Zap className="h-3 w-3 text-violet-400" />
                Especificaciones detectadas
              </div>
              <dl className="grid grid-cols-2 gap-2">
                <SpecRow label="Material" value={fmt(extraction.material)} />
                <SpecRow label="Tolerancia (mm)" value={fmt(extraction.toleranceMm)} mono />
                <SpecRow label="Acabado" value={fmt(extraction.finish)} />
                <SpecRow label="Fecha límite" value={fmt(extraction.deadline)} mono />
                <SpecRow label="Urgencia" value={fmt(extraction.urgency)}>
                  {extraction.urgency && (
                    <Badge
                      variant={URGENCY_VARIANT[extraction.urgency.toLowerCase()] ?? 'cyan'}
                      className="mt-1"
                    >
                      {extraction.urgency}
                    </Badge>
                  )}
                </SpecRow>
              </dl>
            </div>
          )}
        </CardContent>
      </Card>
    </motion.section>
  );
}

function SpecRow({
  label,
  value,
  mono,
  children,
}: {
  label: string;
  value: string;
  mono?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-white/5 bg-white/[0.02] px-3 py-2">
      <dt className="text-[10px] font-mono uppercase tracking-widest text-zinc-500">{label}</dt>
      <dd className={`mt-0.5 text-sm text-zinc-100 ${mono ? 'font-mono tabular-nums' : ''}`}>
        {children ?? value}
      </dd>
    </div>
  );
}

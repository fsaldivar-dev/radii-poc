import { useQuery } from '@tanstack/react-query';
import { Activity } from 'lucide-react';
import { getHealth } from '../api/jobs';

function HealthDot({ label, ok }: { label: string; ok: boolean }) {
  return (
    <div className="flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-widest text-zinc-500">
      <span
        className={`relative inline-flex h-2 w-2 rounded-full ${
          ok ? 'bg-emerald-400' : 'bg-rose-500'
        }`}
      >
        {ok && (
          <span className="absolute inset-0 rounded-full bg-emerald-400 animate-ping opacity-60" />
        )}
      </span>
      <span className={ok ? 'text-zinc-400' : 'text-rose-400'}>{label}</span>
    </div>
  );
}

export default function Header() {
  const { data, isError } = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 5000,
    retry: false,
  });

  const apiOk = !isError && !!data;

  return (
    <header className="sticky top-0 z-30 backdrop-blur-xl bg-zinc-950/60 border-b border-white/5">
      <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2.5">
            <div className="relative">
              <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 flex items-center justify-center shadow-[0_0_20px_-4px_rgba(34,211,238,0.6)]">
                <Activity className="h-4 w-4 text-zinc-950" strokeWidth={3} />
              </div>
            </div>
            <div className="flex flex-col leading-none">
              <span className="text-2xl font-bold tracking-tight text-gradient-radii">
                RADII
              </span>
              <span className="text-[10px] font-mono uppercase tracking-[0.2em] text-zinc-500 mt-0.5">
                Cotización Geométrica Instantánea
              </span>
            </div>
          </div>
          <div className="hidden md:block h-8 w-px bg-white/5 mx-2" />
          <p className="hidden md:block text-xs text-zinc-400">
            Cotización instantánea desde geometría 2D
          </p>
        </div>

        <div className="flex items-center gap-4 px-3 py-2 rounded-full glass">
          <HealthDot label="API" ok={apiOk} />
          <HealthDot label="Worker" ok={apiOk} />
          <HealthDot label="Ollama" ok={apiOk} />
        </div>
      </div>
    </header>
  );
}

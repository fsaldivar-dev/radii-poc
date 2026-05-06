import { useMemo, useState } from 'react';
import { motion } from 'framer-motion';

export type SilhouettePoint = { x: number; y: number; segmento?: string };

export type SilhouetteStyle = {
  color_relleno?: string;
  color_linea?: string;
  grosor_linea?: number;
};

type Props = {
  points: SilhouettePoint[] | null | undefined;
  style?: SilhouetteStyle;
  isAnimating?: boolean;
  className?: string;
  showPoints?: boolean;
};

const SEGMENT_COLORS: Record<string, string> = {
  cabeza: '#22d3ee',
  cuello: '#67e8f9',
  cuerpo: '#a78bfa',
  punta: '#f472b6',
};

function segmentColor(seg?: string): string {
  if (!seg) return '#64748b';
  return SEGMENT_COLORS[seg.toLowerCase()] ?? '#94a3b8';
}

export default function SilhouetteViz({
  points,
  style,
  isAnimating = false,
  className = '',
  showPoints = true,
}: Props) {
  const [hovered, setHovered] = useState<{ seg?: string; x: number; y: number } | null>(null);

  const computed = useMemo(() => {
    if (!points || points.length === 0) return null;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const p of points) {
      if (p.x < minX) minX = p.x;
      if (p.y < minY) minY = p.y;
      if (p.x > maxX) maxX = p.x;
      if (p.y > maxY) maxY = p.y;
    }
    const width = Math.max(1, maxX - minX);
    const height = Math.max(1, maxY - minY);
    const pad = 0.08;
    const vbW = 1000;
    const vbH = (height / width) * vbW;
    const scaleX = (vbW * (1 - 2 * pad)) / width;
    const scaleY = (vbH * (1 - 2 * pad)) / height;
    const scale = Math.min(scaleX, scaleY);
    const offsetX = (vbW - width * scale) / 2;
    const offsetY = (vbH - height * scale) / 2;
    const projected = points.map((p) => ({
      ...p,
      px: (p.x - minX) * scale + offsetX,
      // Flip Y so the part renders right-side-up like in CAD.
      py: vbH - ((p.y - minY) * scale + offsetY),
    }));
    return { projected, vbW, vbH, bbox: { minX, minY, maxX, maxY } };
  }, [points]);

  if (!computed) {
    return (
      <div
        className={`relative flex items-center justify-center min-h-[400px] rounded-2xl border border-dashed border-white/10 bg-white/[0.02] ${className}`}
      >
        <div className="text-center text-zinc-600 text-sm">
          <div className="font-mono text-xs uppercase tracking-widest mb-2 text-zinc-700">
            Silueta
          </div>
          <div>Esperando geometría…</div>
        </div>
      </div>
    );
  }

  const { projected, vbW, vbH } = computed;
  const polyPoints = projected.map((p) => `${p.px},${p.py}`).join(' ');
  const closedPath = `${polyPoints} ${projected[0].px},${projected[0].py}`;

  const colorRelleno = style?.color_relleno ?? 'rgba(34,211,238,0.06)';
  const grosor = style?.grosor_linea ?? 2;

  // Build per-segment line groups for color highlighting.
  const segmentLines: Array<{ from: typeof projected[0]; to: typeof projected[0]; seg?: string }> = [];
  for (let i = 0; i < projected.length; i++) {
    const a = projected[i];
    const b = projected[(i + 1) % projected.length];
    segmentLines.push({ from: a, to: b, seg: a.segmento });
  }

  // Approximate path length for stroke-dasharray drawing animation.
  const approxLen = useMemo(() => {
    let d = 0;
    for (let i = 0; i < projected.length; i++) {
      const a = projected[i];
      const b = projected[(i + 1) % projected.length];
      d += Math.hypot(b.px - a.px, b.py - a.py);
    }
    return Math.ceil(d);
  }, [projected]);

  return (
    <div className={`relative w-full h-full ${className}`}>
      <svg
        viewBox={`0 0 ${vbW} ${vbH}`}
        className="w-full h-full block"
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-label="Visualización de la silueta"
      >
        <defs>
          <linearGradient id="silFill" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="rgba(34,211,238,0.10)" />
            <stop offset="100%" stopColor="rgba(139,92,246,0.10)" />
          </linearGradient>
          <linearGradient id="silStroke" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#22d3ee" />
            <stop offset="100%" stopColor="#8b5cf6" />
          </linearGradient>
          <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M 40 0 L 0 0 0 40" fill="none" stroke="rgba(255,255,255,0.03)" strokeWidth="1" />
          </pattern>
        </defs>

        <rect width={vbW} height={vbH} fill="url(#grid)" />

        {/* bbox tenue */}
        <rect
          x={Math.min(...projected.map((p) => p.px))}
          y={Math.min(...projected.map((p) => p.py))}
          width={Math.max(...projected.map((p) => p.px)) - Math.min(...projected.map((p) => p.px))}
          height={Math.max(...projected.map((p) => p.py)) - Math.min(...projected.map((p) => p.py))}
          fill="none"
          stroke="rgba(255,255,255,0.08)"
          strokeDasharray="6 6"
          strokeWidth={1}
        />

        {/* relleno */}
        <motion.polygon
          points={polyPoints}
          fill={style?.color_relleno ? colorRelleno : 'url(#silFill)'}
          initial={{ opacity: 0 }}
          animate={{ opacity: isAnimating ? 0.4 : 1 }}
          transition={{ duration: 0.8, delay: isAnimating ? 1.2 : 0 }}
        />

        {/* trazado total con animación de dibujo */}
        {isAnimating ? (
          <motion.polyline
            points={closedPath}
            fill="none"
            stroke="url(#silStroke)"
            strokeWidth={grosor + 1}
            strokeLinejoin="round"
            strokeLinecap="round"
            filter="url(#glow)"
            initial={{ strokeDasharray: approxLen, strokeDashoffset: approxLen }}
            animate={{ strokeDashoffset: 0 }}
            transition={{ duration: 2.2, ease: 'easeInOut' }}
          />
        ) : (
          <>
            {/* base line */}
            <polyline
              points={closedPath}
              fill="none"
              stroke={style?.color_linea ?? 'url(#silStroke)'}
              strokeWidth={grosor}
              strokeLinejoin="round"
              strokeLinecap="round"
              opacity={0.4}
            />
            {/* per-segment overlays for color hint */}
            {segmentLines.map((s, i) => (
              <line
                key={i}
                x1={s.from.px}
                y1={s.from.py}
                x2={s.to.px}
                y2={s.to.py}
                stroke={segmentColor(s.seg)}
                strokeWidth={grosor + 0.5}
                strokeLinecap="round"
                opacity={hovered?.seg && hovered.seg !== s.seg ? 0.25 : 0.95}
                onMouseEnter={() => setHovered({ seg: s.seg, x: s.from.px, y: s.from.py })}
                onMouseLeave={() => setHovered(null)}
                style={{ cursor: s.seg ? 'pointer' : 'default' }}
              />
            ))}
          </>
        )}

        {/* puntos */}
        {showPoints && !isAnimating && projected.length <= 600 && (
          <g>
            {projected.map((p, i) => (
              <circle
                key={i}
                cx={p.px}
                cy={p.py}
                r={1.6}
                fill={segmentColor(p.segmento)}
                opacity={0.85}
              />
            ))}
          </g>
        )}

        {hovered?.seg && (
          <g pointerEvents="none">
            <rect
              x={hovered.x + 8}
              y={hovered.y - 22}
              width={Math.max(60, hovered.seg.length * 9 + 18)}
              height={22}
              rx={5}
              fill="rgba(10,10,15,0.9)"
              stroke="rgba(34,211,238,0.4)"
            />
            <text
              x={hovered.x + 17}
              y={hovered.y - 7}
              fill="#22d3ee"
              fontSize={12}
              fontFamily="JetBrains Mono, monospace"
            >
              {hovered.seg}
            </text>
          </g>
        )}
      </svg>

      {/* footer overlay info */}
      <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between text-[10px] font-mono uppercase tracking-widest text-zinc-500 pointer-events-none">
        <span>{projected.length.toLocaleString()} pts</span>
        <span className="flex items-center gap-3">
          {Object.entries(SEGMENT_COLORS).map(([name, color]) => {
            const has = projected.some((p) => (p.segmento ?? '').toLowerCase() === name);
            if (!has) return null;
            return (
              <span key={name} className="flex items-center gap-1.5">
                <span
                  className="inline-block w-2 h-2 rounded-full"
                  style={{ background: color, boxShadow: `0 0 6px ${color}` }}
                />
                {name}
              </span>
            );
          })}
        </span>
      </div>
    </div>
  );
}

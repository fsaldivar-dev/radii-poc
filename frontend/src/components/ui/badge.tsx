import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '../../lib/utils';

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors',
  {
    variants: {
      variant: {
        default: 'bg-white/5 border-white/10 text-zinc-200',
        cyan: 'bg-cyan-400/10 border-cyan-400/30 text-cyan-300',
        violet: 'bg-violet-500/10 border-violet-500/30 text-violet-300',
        green: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300',
        amber: 'bg-amber-500/10 border-amber-500/30 text-amber-300',
        rose: 'bg-rose-500/10 border-rose-500/30 text-rose-300',
        outline: 'border-white/15 text-zinc-300',
      },
    },
    defaultVariants: { variant: 'default' },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };

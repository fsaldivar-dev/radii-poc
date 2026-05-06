import * as React from 'react';
import * as ProgressPrimitive from '@radix-ui/react-progress';
import { cn } from '../../lib/utils';

interface Props extends React.ComponentPropsWithoutRef<typeof ProgressPrimitive.Root> {
  value?: number;
  shimmer?: boolean;
}

const Progress = React.forwardRef<React.ElementRef<typeof ProgressPrimitive.Root>, Props>(
  ({ className, value = 0, shimmer = false, ...props }, ref) => (
    <ProgressPrimitive.Root
      ref={ref}
      className={cn(
        'relative h-2 w-full overflow-hidden rounded-full bg-white/5 border border-white/5',
        className,
      )}
      {...props}
    >
      <ProgressPrimitive.Indicator
        className="h-full bg-gradient-to-r from-cyan-400 to-violet-500 transition-all duration-500 ease-out shadow-[0_0_12px_rgba(34,211,238,0.6)]"
        style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
      />
      {shimmer && (
        <div className="absolute inset-0 animate-shimmer pointer-events-none" />
      )}
    </ProgressPrimitive.Root>
  ),
);
Progress.displayName = 'Progress';

export { Progress };

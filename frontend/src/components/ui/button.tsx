import * as React from 'react';
import { Slot } from '@radix-ui/react-slot';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '../../lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium ring-offset-background transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/60 focus-visible:ring-offset-2 focus-visible:ring-offset-zinc-950 disabled:pointer-events-none disabled:opacity-50 active:scale-[0.98]',
  {
    variants: {
      variant: {
        default:
          'bg-gradient-to-br from-cyan-400 to-violet-500 text-zinc-950 font-semibold shadow-[0_0_20px_-4px_rgba(34,211,238,0.6)] hover:shadow-[0_0_28px_-2px_rgba(34,211,238,0.8)] hover:brightness-110',
        destructive:
          'bg-rose-500/90 text-white hover:bg-rose-500 shadow-[0_0_18px_-6px_rgba(244,63,94,0.7)]',
        outline:
          'border border-white/15 bg-white/5 backdrop-blur-md text-zinc-100 hover:bg-white/10 hover:border-white/25',
        ghost: 'text-zinc-300 hover:bg-white/5 hover:text-white',
        secondary:
          'bg-white/5 text-zinc-100 border border-white/10 hover:bg-white/10',
      },
      size: {
        default: 'h-10 px-5 py-2',
        sm: 'h-8 px-3 text-xs',
        lg: 'h-12 px-8 text-base',
        icon: 'h-10 w-10',
      },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button';
    return (
      <Comp
        ref={ref}
        className={cn(buttonVariants({ variant, size }), className)}
        {...props}
      />
    );
  },
);
Button.displayName = 'Button';

export { Button, buttonVariants };

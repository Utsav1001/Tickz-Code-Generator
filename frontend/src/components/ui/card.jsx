import React from 'react';
import { cn } from '@/lib/utils';

export function Card({ className, elevated = false, ...props }) {
  return (
    <div
      className={cn(
        'rounded-xl border transition-colors',
        elevated
          ? 'bg-white dark:bg-zinc-900 border-zinc-200 dark:border-white/10 shadow-md dark:shadow-[0_0_0_1px_rgba(255,255,255,0.06),0_12px_32px_-4px_rgba(0,0,0,0.65)]'
          : 'bg-white/95 dark:bg-zinc-900/70 border-zinc-200/90 dark:border-white/[0.08] shadow-sm dark:shadow-[0_0_0_1px_rgba(255,255,255,0.04)]',
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }) {
  return <div className={cn('flex flex-col space-y-1.5 p-5', className)} {...props} />;
}

export function CardTitle({ className, ...props }) {
  return (
    <h3
      className={cn('text-base font-semibold tracking-tight text-zinc-950 dark:text-zinc-50', className)}
      {...props}
    />
  );
}

export function CardDescription({ className, ...props }) {
  return (
    <p className={cn('text-sm text-zinc-500 dark:text-zinc-400 leading-relaxed', className)} {...props} />
  );
}

export function CardContent({ className, ...props }) {
  return <div className={cn('p-5 pt-0', className)} {...props} />;
}

export function CardFooter({ className, ...props }) {
  return <div className={cn('flex items-center p-5 pt-0', className)} {...props} />;
}

import React, { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { cn } from '@/lib/utils';

export function Tooltip({ content, children, className, side = 'top' }) {
  const [open, setOpen] = useState(false);

  return (
    <span
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      <AnimatePresence>
        {open && content && (
          <motion.span
            role="tooltip"
            initial={{ opacity: 0, y: side === 'top' ? 4 : -4, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: side === 'top' ? 4 : -4, scale: 0.97 }}
            transition={{ duration: 0.14 }}
            className={cn(
              'pointer-events-none absolute left-1/2 -translate-x-1/2 z-50 w-max max-w-[260px] rounded-lg px-2.5 py-1.5 text-[11px] leading-snug shadow-lg',
              'bg-zinc-900 text-zinc-100 border border-white/10 dark:bg-zinc-800 dark:text-zinc-100',
              side === 'top' ? 'bottom-full mb-2' : 'top-full mt-2',
              className
            )}
          >
            {content}
          </motion.span>
        )}
      </AnimatePresence>
    </span>
  );
}

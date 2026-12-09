import React, { useEffect } from 'react';
import { AlertCircle, CheckCircle, Info, X } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';

export function Toast({ toast, onDismiss }) {
  if (!toast) return null;

  const { id, type = 'error', title, message, duration = 6000 } = toast;

  useEffect(() => {
    if (duration > 0) {
      const timer = setTimeout(() => {
        onDismiss(id);
      }, duration);
      return () => clearTimeout(timer);
    }
  }, [id, duration, onDismiss]);

  const typeConfig = {
    error: {
      border: 'border-rose-300 dark:border-rose-500/30',
      bg: 'bg-white/95 dark:bg-zinc-900/95',
      iconBg: 'bg-rose-100 dark:bg-rose-500/15 text-rose-600 dark:text-rose-400',
      titleColor: 'text-rose-950 dark:text-rose-200',
      Icon: AlertCircle,
    },
    success: {
      border: 'border-emerald-300 dark:border-emerald-500/30',
      bg: 'bg-white/95 dark:bg-zinc-900/95',
      iconBg: 'bg-emerald-100 dark:bg-emerald-500/15 text-emerald-600 dark:text-emerald-400',
      titleColor: 'text-emerald-950 dark:text-emerald-200',
      Icon: CheckCircle,
    },
    info: {
      border: 'border-indigo-300 dark:border-indigo-500/30',
      bg: 'bg-white/95 dark:bg-zinc-900/95',
      iconBg: 'bg-indigo-100 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400',
      titleColor: 'text-indigo-950 dark:text-indigo-200',
      Icon: Info,
    },
  };

  const config = typeConfig[type] || typeConfig.error;
  const IconComponent = config.Icon;

  return (
    <motion.div
      role="alert"
      initial={{ opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: 8, scale: 0.97 }}
      transition={{ duration: 0.18 }}
      className={`flex items-start gap-3 p-3.5 rounded-xl border shadow-xl backdrop-blur-md max-w-md w-full pointer-events-auto ${config.border} ${config.bg}`}
    >
      <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 ${config.iconBg}`}>
        <IconComponent className="w-4 h-4" />
      </div>

      <div className="flex-1 min-w-0 pr-1">
        {title && (
          <h4 className={`text-xs font-semibold leading-tight ${config.titleColor}`}>
            {title}
          </h4>
        )}
        <p className="text-[11.5px] font-mono text-zinc-600 dark:text-zinc-300 mt-0.5 leading-snug break-words">
          {message}
        </p>
      </div>

      <button
        type="button"
        onClick={() => onDismiss(id)}
        aria-label="Dismiss notification"
        className="text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 transition-colors p-1 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
        title="Dismiss notification"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </motion.div>
  );
}

export function ToastContainer({ toasts, onDismiss }) {
  if (!toasts || toasts.length === 0) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-md w-full pointer-events-none px-4 sm:px-0">
      <AnimatePresence mode="popLayout">
        {toasts.map((toast) => (
          <Toast key={toast.id} toast={toast} onDismiss={onDismiss} />
        ))}
      </AnimatePresence>
    </div>
  );
}

export default ToastContainer;

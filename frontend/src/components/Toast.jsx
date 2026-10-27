import React, { useEffect } from 'react';
import { AlertCircle, CheckCircle, Info, X } from 'lucide-react';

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
      border: 'border-red-300 dark:border-red-800',
      bg: 'bg-white dark:bg-slate-900',
      iconBg: 'bg-red-100 dark:bg-red-950/80 text-red-600 dark:text-red-400',
      titleColor: 'text-red-900 dark:text-red-200',
      Icon: AlertCircle,
    },
    success: {
      border: 'border-emerald-300 dark:border-emerald-800',
      bg: 'bg-white dark:bg-slate-900',
      iconBg: 'bg-emerald-100 dark:bg-emerald-950/80 text-emerald-600 dark:text-emerald-400',
      titleColor: 'text-emerald-900 dark:text-emerald-200',
      Icon: CheckCircle,
    },
    info: {
      border: 'border-sky-300 dark:border-sky-800',
      bg: 'bg-white dark:bg-slate-900',
      iconBg: 'bg-sky-100 dark:bg-sky-950/80 text-sky-600 dark:text-sky-400',
      titleColor: 'text-sky-900 dark:text-sky-200',
      Icon: Info,
    },
  };

  const config = typeConfig[type] || typeConfig.error;
  const IconComponent = config.Icon;

  return (
    <div
      role="alert"
      className={`flex items-start gap-3 p-4 rounded-xl border shadow-xl backdrop-blur-md transition-all duration-300 max-w-md w-full pointer-events-auto ${config.border} ${config.bg}`}
    >
      <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 ${config.iconBg}`}>
        <IconComponent className="w-4 h-4" />
      </div>

      <div className="flex-1 min-w-0 pr-1">
        {title && (
          <h4 className={`text-xs font-bold leading-tight ${config.titleColor}`}>
            {title}
          </h4>
        )}
        <p className="text-[11.5px] font-mono text-slate-600 dark:text-slate-300 mt-0.5 leading-snug break-words">
          {message}
        </p>
      </div>

      <button
        type="button"
        onClick={() => onDismiss(id)}
        className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors p-1 rounded-md"
        title="Dismiss notification"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}

export function ToastContainer({ toasts, onDismiss }) {
  if (!toasts || toasts.length === 0) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-md w-full pointer-events-none px-4 sm:px-0">
      {toasts.map((toast) => (
        <Toast key={toast.id} toast={toast} onDismiss={onDismiss} />
      ))}
    </div>
  );
}

export default ToastContainer;

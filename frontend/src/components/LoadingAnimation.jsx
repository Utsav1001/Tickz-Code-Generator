import React from 'react';
import { BlurFade } from '@/components/ui/blur-fade';

export function LoadingAnimation({ onCancel }) {
  return (
    <BlurFade duration={0.25} blur="4px">
      <div className="flex flex-col items-center justify-center min-h-[420px] py-16 px-4">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-10 sm:p-12 shadow-sm flex flex-col items-center text-center max-w-sm w-full">
          <div className="w-10 h-10 mb-5 rounded-full border-2 border-slate-200 dark:border-slate-700 border-t-slate-900 dark:border-t-slate-100 animate-spin" />

          <h3 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100 mb-1">
            Converting Diagram
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-6">
            Generating vector preview and LaTeX source...
          </p>

          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="text-xs text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 transition-colors underline-offset-4 hover:underline"
            >
              Cancel
            </button>
          )}
        </div>
      </div>
    </BlurFade>
  );
}

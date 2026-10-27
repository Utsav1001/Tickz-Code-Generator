import React from 'react';
import { BlurFade } from '@/components/ui/blur-fade';
import { BorderBeam } from '@/components/ui/border-beam';

export function LoadingAnimation({ onCancel }) {
  return (
    <BlurFade duration={0.35} blur="6px">
      <div className="flex flex-col items-center justify-center min-h-[460px] py-16 px-4">
        {/* Sleek Minimalist Loading Card */}
        <div className="relative rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 p-10 sm:p-14 shadow-xl backdrop-blur-md flex flex-col items-center text-center max-w-sm w-full overflow-hidden">
          <BorderBeam
            size={120}
            duration={6}
            colorFrom="#0284c7"
            colorTo="#6366f1"
            borderWidth={1.5}
          />

          {/* Glowing Ambient Radial Backdrop */}
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none opacity-40 dark:opacity-30">
            <div className="w-48 h-48 rounded-full bg-sky-500/20 blur-2xl animate-pulse" />
          </div>

          {/* Multi-Ring High-End Loading Animation */}
          <div className="relative w-20 h-20 mb-6 flex items-center justify-center">
            {/* Outer pulsating ring */}
            <div className="absolute inset-0 rounded-full border-2 border-sky-500/20 dark:border-sky-400/20 animate-ping opacity-30" />

            {/* Middle rotating dash ring */}
            <div className="absolute inset-1 rounded-full border-2 border-transparent border-t-sky-500 border-r-indigo-500 dark:border-t-sky-400 dark:border-r-indigo-400 animate-spin [animation-duration:1.4s]" />

            {/* Inner counter-rotating ring */}
            <div className="absolute inset-3.5 rounded-full border-2 border-transparent border-b-sky-400 border-l-sky-500 dark:border-b-sky-300 dark:border-l-sky-400 animate-spin [animation-duration:0.9s] [animation-direction:reverse]" />

            {/* Center glowing core */}
            <div className="w-3.5 h-3.5 rounded-full bg-gradient-to-tr from-sky-500 to-indigo-500 shadow-lg shadow-sky-500/50 animate-pulse" />
          </div>

          {/* Clean status message */}
          <h3 className="text-sm font-semibold tracking-tight text-slate-800 dark:text-slate-100 mb-1">
            Compiling TikZ Diagram
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 font-mono mb-6">
            Synthesizing standalone LaTeX...
          </p>

          {/* Optional Subtle Cancel Action */}
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="text-[11.5px] font-mono text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition-colors underline-offset-4 hover:underline"
            >
              Cancel
            </button>
          )}
        </div>
      </div>
    </BlurFade>
  );
}

export default LoadingAnimation;

import React, { useRef, useState } from 'react';
import { BlurFade } from '@/components/ui/blur-fade';
import {
  Upload,
  RefreshCw,
  FileCode,
  GitBranch,
  Boxes,
  LineChart,
  Layers,
  ScanLine,
  Code2,
  Pencil,
} from 'lucide-react';

export function UploadForm({
  onUpload,
  isUploading,
  uploadError,
  derulingMode,
  setDerulingMode,
  onOpenEditor,
}) {
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef(null);

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      onUpload(e.dataTransfer.files[0]);
    }
  };

  return (
    <div className="upload-view max-w-5xl mx-auto py-6 sm:py-10 px-2">
      {/* Clean SaaS Hero Header */}
      <BlurFade delay={0.04} duration={0.25}>
        <div className="hero-section text-center max-w-2xl mx-auto mb-8">
          <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900 dark:text-slate-50 mb-3 leading-tight">
            Convert Diagram Sketches into Clean TikZ
          </h1>
          <p className="text-slate-600 dark:text-slate-400 text-sm sm:text-[15px] leading-relaxed">
            Upload a notebook sketch, whiteboard photo, or diagram scan to generate
            editable LaTeX TikZ source and print-ready SVG or PDF exports.
          </p>
        </div>
      </BlurFade>

      {/* Primary Upload Card */}
      <BlurFade delay={0.08} duration={0.25}>
        <div className="relative max-w-3xl mx-auto mb-8">
          <div
            className={`relative rounded-xl border transition-all duration-150 p-5 sm:p-7 text-center cursor-pointer ${
              dragOver
                ? 'border-slate-900 dark:border-slate-300 bg-slate-50 dark:bg-slate-900 shadow-md'
                : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-slate-300 dark:hover:border-slate-700 shadow-sm'
            } ${isUploading ? 'opacity-70 pointer-events-none' : ''}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  onUpload(e.target.files[0]);
                }
              }}
            />

            <div className="rounded-lg border border-dashed border-slate-300 dark:border-slate-700 bg-slate-50/70 dark:bg-slate-950/50 px-4 py-8 sm:py-10 flex flex-col items-center justify-center gap-4">
              <div className="w-11 h-11 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-center shadow-2xs">
                {isUploading ? (
                  <RefreshCw className="w-5 h-5 animate-spin text-slate-700 dark:text-slate-200" />
                ) : (
                  <Upload className="w-5 h-5 text-slate-700 dark:text-slate-200" />
                )}
              </div>

              <div className="space-y-1">
                <h3 className="text-sm sm:text-base font-medium text-slate-900 dark:text-slate-100">
                  {isUploading
                    ? 'Uploading and processing diagram...'
                    : 'Drop your diagram image here, or browse from device'}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Supports PNG, JPG, JPEG, and WebP &bull; Ruled paper, plain paper, whiteboard, or digital exports
                </p>
              </div>

              {/* Action row */}
              <div
                className="pt-2 flex flex-wrap items-center justify-center gap-3"
                onClick={(e) => e.stopPropagation()}
              >
                <button
                  type="button"
                  className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 dark:bg-white dark:hover:bg-slate-100 text-white dark:text-slate-900 text-xs font-medium transition-colors flex items-center gap-2 shadow-2xs active:scale-[0.98]"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                >
                  <FileCode className="w-4 h-4" />
                  <span>Select Image</span>
                </button>

                <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs text-slate-700 dark:text-slate-300 select-none">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Ruling Removal:
                  </span>
                  <div className="inline-flex rounded-md bg-slate-100 dark:bg-slate-800 p-0.5">
                    {['auto', 'on', 'off'].map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setDerulingMode(mode)}
                        className={`px-2.5 py-0.5 rounded text-[11px] font-medium capitalize transition-colors ${
                          derulingMode === mode
                            ? 'bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 shadow-2xs'
                            : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
                        }`}
                      >
                        {mode}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {onOpenEditor && (
              <div
                className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 cursor-default"
                onClick={(e) => e.stopPropagation()}
              >
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  No sketch handy? Build a flowchart or block diagram directly on the canvas.
                </span>
                <button
                  type="button"
                  onClick={onOpenEditor}
                  className="shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white text-xs font-medium shadow-sm shadow-indigo-500/25 transition-all cursor-pointer active:scale-[0.98]"
                >
                  <Pencil className="w-3.5 h-3.5 text-white" />
                  <span>Open Visual Editor</span>
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide bg-white/20 text-white">
                    Beta
                  </span>
                </button>
              </div>
            )}
          </div>
        </div>
      </BlurFade>

      {/* Error alert if any */}
      {uploadError && (
        <div className="max-w-2xl mx-auto mb-6 p-3.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-600 dark:text-red-400 text-xs font-mono text-center">
          {uploadError}
        </div>
      )}

      {/* Supported Diagram Types */}
      <BlurFade delay={0.12} duration={0.25}>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-4xl mx-auto mb-7">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
            <div className="flex items-center gap-2.5 mb-1.5">
              <div className="w-7 h-7 rounded-md bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center text-slate-700 dark:text-slate-300">
                <GitBranch className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                Flowcharts
              </h4>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Terminals, circles, decisions, parallel branches, and loop-back connectors.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
            <div className="flex items-center gap-2.5 mb-1.5">
              <div className="w-7 h-7 rounded-md bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center text-slate-700 dark:text-slate-300">
                <Boxes className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                Block &amp; System Diagrams
              </h4>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Multi-block architectures, bus routing, bidirectional edges, and math labels.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
            <div className="flex items-center gap-2.5 mb-1.5">
              <div className="w-7 h-7 rounded-md bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center text-slate-700 dark:text-slate-300">
                <LineChart className="w-3.5 h-3.5" />
              </div>
              <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                Function Plots
              </h4>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Multi-curve graphs, marked points, and symbolic &pi; or fraction axis ticks.
            </p>
          </div>
        </div>
      </BlurFade>
    </div>
  );
}

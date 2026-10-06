import React, { useRef, useState } from 'react';
import { BorderBeam } from '@/components/ui/border-beam';
import { BlurFade } from '@/components/ui/blur-fade';
import { Upload, RefreshCw, FileCode } from 'lucide-react';

export function UploadForm({
  onUpload,
  isUploading,
  uploadError,
  derulingEnabled,
  setDerulingEnabled,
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

  const pipelineStages = [
    { num: '01', name: 'Upload', desc: 'Raw photo' },
    { num: '02', name: 'Preprocess', desc: 'OpenCV derule' },
    { num: '03', name: 'VLM Extract', desc: 'Qwen 3.8-27b' },
    { num: '04', name: 'RAG Match', desc: 'pgvector cosine' },
    { num: '05', name: 'Generate', desc: 'Okabe-Ito TikZ' },
    { num: '06', name: 'Compile', desc: 'LaTeXmk + retry' },
    { num: '07', name: 'Deliver', desc: 'SVG / PDF / PNG' },
  ];

  return (
    <div className="upload-view max-w-4xl mx-auto">
      {/* Restrained Technical Header */}
      <BlurFade delay={0.05} duration={0.3}>
        <div className="hero-section text-center max-w-xl mx-auto mb-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 text-[11px] font-mono text-slate-600 dark:text-slate-300 shadow-sm mb-3">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
            <span>9 OpenTikZ Templates &bull; pgvector RAG</span>
          </div>

          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-slate-900 dark:text-slate-100 mb-2">
            Sketch-to-TikZ Compiler
          </h1>
          <p className="text-slate-500 dark:text-slate-400 text-xs sm:text-sm leading-relaxed">
            Autonomous pipeline converting hand-drawn flowchart sketches into validated,
            compilable LaTeX TikZ code with bounded self-correction loops.
          </p>
        </div>
      </BlurFade>

      {/* Tightened, Functional Dropzone */}
      <BlurFade delay={0.1} duration={0.3}>
        <div className="relative max-w-2xl mx-auto">
          <div
            className={`relative rounded-xl border transition-all duration-200 p-6 sm:p-7 text-center cursor-pointer overflow-hidden backdrop-blur-sm ${
              dragOver
                ? 'border-sky-500 bg-sky-50/50 dark:bg-sky-950/20 shadow-md'
                : 'border-slate-300 dark:border-slate-800 bg-white dark:bg-slate-900/50 hover:border-slate-400 dark:hover:border-slate-700 shadow-sm dark:shadow-lg'
            } ${isUploading ? 'opacity-70 pointer-events-none' : ''}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            {/* Subtle border beam */}
            <BorderBeam
              size={120}
              duration={12}
              colorFrom="#0ea5e9"
              colorTo="#6366f1"
              borderWidth={1}
            />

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

            {/* Functional Content Layout */}
            <div className="flex flex-col items-center justify-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-slate-100 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700/80 flex items-center justify-center text-slate-600 dark:text-slate-300 shadow-sm">
                {isUploading ? (
                  <RefreshCw className="w-5 h-5 animate-spin text-sky-500" />
                ) : (
                  <Upload className="w-5 h-5 text-sky-500" />
                )}
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200 mb-0.5">
                  {isUploading
                    ? 'Uploading and processing sketch...'
                    : 'Drop diagram photograph or click to browse'}
                </h3>
                <p className="text-[11.5px] text-slate-500 dark:text-slate-400 font-mono">
                  Accepts PNG, JPG, JPEG, WebP &bull; Phone photos, whiteboard sketches & scans
                </p>
              </div>

              {/* Action row with Browse button & Deruling Toggle */}
              <div className="pt-2 flex flex-wrap items-center justify-center gap-3" onClick={(e) => e.stopPropagation()}>
                <button
                  type="button"
                  className="px-3.5 py-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-750 text-xs font-medium text-slate-800 dark:text-slate-200 transition-all flex items-center gap-1.5 shadow-sm active:scale-95"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                >
                  <FileCode className="w-3.5 h-3.5 text-sky-500" />
                  <span>Browse File</span>
                </button>

                {/* Restyled Clean OpenCV Deruling Switch */}
                <div
                  className="inline-flex items-center gap-2.5 px-3 py-1.5 rounded-md bg-slate-100 dark:bg-slate-950/80 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-300 transition-colors hover:border-slate-300 dark:hover:border-slate-700 select-none cursor-pointer"
                  onClick={() => setDerulingEnabled(!derulingEnabled)}
                >
                  <div className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      className="sr-only"
                      checked={derulingEnabled}
                      onChange={(e) => setDerulingEnabled(e.target.checked)}
                    />
                    <div className={`w-7 h-4 rounded-full transition-colors duration-200 ease-in-out relative ${
                      derulingEnabled ? 'bg-sky-500' : 'bg-slate-400 dark:bg-slate-700'
                    }`}>
                      <div className={`w-3 h-3 rounded-full bg-white transition-transform duration-200 ease-in-out absolute top-0.5 left-0.5 shadow-sm ${
                        derulingEnabled ? 'translate-x-3' : 'translate-x-0'
                      }`} />
                    </div>
                  </div>
                  <span className="font-mono text-[11px] text-slate-700 dark:text-slate-300">
                    Auto-Remove Notebook Ruling Lines (OpenCV)
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </BlurFade>

      {/* Error alert if any */}
      {uploadError && (
        <BlurFade delay={0.05}>
          <div className="max-w-2xl mx-auto mt-3 p-3 rounded-lg bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-500/40 text-red-700 dark:text-red-200 text-xs flex items-center gap-2 font-mono">
            <span>⚠️</span>
            <span>{uploadError}</span>
          </div>
        </BlurFade>
      )}

      {/* Connected Pipeline Sequence Strip (Compact engineering architecture) */}
      <BlurFade delay={0.15} duration={0.3}>
        <div className="max-w-3xl mx-auto mt-8 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/40 shadow-sm backdrop-blur-sm">
          <div className="flex items-center justify-between mb-3 px-1">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-sky-500"></span>
              Execution Pipeline Architecture
            </span>
            <span className="text-[10px] font-mono text-slate-400 dark:text-slate-500">Autonomous &bull; Bounded Retries</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
            {pipelineStages.map((st) => (
              <div
                key={st.num}
                className="flex flex-col items-center p-2 rounded-lg bg-slate-50 dark:bg-slate-950/70 border border-slate-200 dark:border-slate-800 text-center transition-colors"
              >
                <span className="text-[10px] font-mono text-slate-400 dark:text-slate-500">{st.num}</span>
                <span className="font-semibold text-slate-800 dark:text-slate-200 text-xs mt-0.5">{st.name}</span>
                <span className="text-[10px] font-mono text-slate-500 dark:text-slate-400 mt-0.5 truncate max-w-full">
                  {st.desc}
                </span>
              </div>
            ))}
          </div>
        </div>
      </BlurFade>
    </div>
  );
}

export default UploadForm;

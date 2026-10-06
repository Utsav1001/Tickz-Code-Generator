import React, { useRef, useState } from 'react';
import { BorderBeam } from '@/components/ui/border-beam';
import { ShimmerButton } from '@/components/ui/shimmer-button';
import { MagicCard } from '@/components/ui/magic-card';
import { BlurFade } from '@/components/ui/blur-fade';
import { AnimatedGradientText } from '@/components/ui/animated-gradient-text';
import { Upload, Sparkles, Layers, RefreshCw, Cpu, Image as ImageIcon } from 'lucide-react';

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

  return (
    <div className="upload-view">
      {/* Hero Section with BlurFade and Animated Gradient Text */}
      <BlurFade delay={0.1} duration={0.5}>
        <div className="hero-section text-center max-w-2xl mx-auto mb-8">
          <div className="inline-flex items-center gap-2 mb-4 px-3 py-1 rounded-full border border-sky-500/30 bg-sky-500/10 backdrop-blur-sm">
            <Sparkles className="w-3.5 h-3.5 text-sky-400" />
            <AnimatedGradientText speed={1.2} colorFrom="#38bdf8" colorTo="#818cf8" className="text-xs font-semibold tracking-wide">
              Autonomous Diagram-to-TikZ Synthesis Engine
            </AnimatedGradientText>
          </div>

          <h1 className="hero-title text-3xl sm:text-4xl font-extrabold tracking-tight mb-3">
            Hand-Drawn Sketches into{' '}
            <span className="bg-gradient-to-r from-sky-400 via-indigo-400 to-purple-400 bg-clip-text text-transparent">
              Verified TikZ Code
            </span>
          </h1>
          <p className="hero-description text-slate-400 text-sm sm:text-base leading-relaxed">
            Convert photos of whiteboard & paper sketches into publication-ready,
            compilable LaTeX TikZ figures using parametric OpenTikZ templates and dual self-correction loops.
          </p>
        </div>
      </BlurFade>

      {/* Upload Dropzone Container with BorderBeam */}
      <BlurFade delay={0.2} duration={0.5}>
        <div className="relative max-w-2xl mx-auto">
          <div
            className={`relative rounded-2xl border transition-all duration-300 p-8 sm:p-10 text-center cursor-pointer overflow-hidden backdrop-blur-md ${
              dragOver
                ? 'border-sky-400 bg-sky-950/30 shadow-[0_0_30px_rgba(56,189,248,0.25)]'
                : 'border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900/80 shadow-xl'
            } ${isUploading ? 'opacity-80 pointer-events-none' : ''}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            {/* Magic UI Border Beam Effect */}
            <BorderBeam
              size={180}
              duration={10}
              colorFrom="#38bdf8"
              colorTo="#818cf8"
              borderWidth={1.5}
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

            {/* Dropzone Visuals */}
            <div className="flex flex-col items-center justify-center gap-4">
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-sky-500/20 to-indigo-500/10 border border-sky-500/30 flex items-center justify-center text-sky-400 shadow-inner">
                {isUploading ? (
                  <RefreshCw className="w-8 h-8 animate-spin text-sky-400" />
                ) : (
                  <Upload className="w-8 h-8 transition-transform group-hover:-translate-y-1" />
                )}
              </div>

              <div>
                <h3 className="text-lg font-bold text-slate-100 mb-1">
                  {isUploading
                    ? 'Uploading & Processing Sketch...'
                    : 'Drop your hand-drawn diagram photo here'}
                </h3>
                <p className="text-xs text-slate-400">
                  Supports phone photos & scans (PNG, JPG, JPEG, WebP)
                </p>
              </div>

              {/* Shimmer Button for explicit click to browse */}
              <div className="pt-2" onClick={(e) => e.stopPropagation()}>
                <ShimmerButton
                  shimmerColor="#38bdf8"
                  shimmerSize="0.1em"
                  shimmerDuration="2.5s"
                  borderRadius="10px"
                  background="rgba(15, 23, 42, 0.9)"
                  className="px-5 py-2.5 text-xs font-semibold text-slate-200 border border-slate-700/80 hover:border-sky-500/50 shadow-md"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                >
                  <span className="flex items-center gap-2">
                    <ImageIcon className="w-4 h-4 text-sky-400" />
                    Browse Photo
                  </span>
                </ShimmerButton>
              </div>

              {/* Deruling Toggle Switch */}
              <div
                className="mt-3 inline-flex items-center gap-3 px-4 py-2 rounded-full bg-slate-950/70 border border-slate-800 text-xs text-slate-300"
                onClick={(e) => e.stopPropagation()}
              >
                <label className="relative inline-flex items-center cursor-pointer">
                  <input
                    type="checkbox"
                    className="sr-only peer"
                    checked={derulingEnabled}
                    onChange={(e) => setDerulingEnabled(e.target.checked)}
                  />
                  <div className="w-9 h-5 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-sky-500"></div>
                </label>
                <span className="select-none font-medium text-slate-300">
                  Auto-Remove Notebook Ruling Lines (OpenCV)
                </span>
              </div>
            </div>
          </div>
        </div>
      </BlurFade>

      {/* Error alert if any */}
      {uploadError && (
        <BlurFade delay={0.1}>
          <div className="max-w-2xl mx-auto mt-4 p-3 rounded-xl bg-red-950/40 border border-red-500/40 text-red-200 text-xs flex items-center gap-2">
            <span>⚠️</span>
            <span>{uploadError}</span>
          </div>
        </BlurFade>
      )}

      {/* Feature Highlights Grid with MagicCard Hover Effects */}
      <BlurFade delay={0.3} duration={0.5}>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-4xl mx-auto mt-12">
          <MagicCard
            gradientColor="#0284c7"
            gradientSize={180}
            gradientOpacity={0.25}
            className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-5 backdrop-blur-sm"
          >
            <div className="w-9 h-9 rounded-lg bg-sky-500/10 border border-sky-500/20 flex items-center justify-center text-sky-400 mb-3">
              <Sparkles className="w-5 h-5" />
            </div>
            <h4 className="text-sm font-bold text-slate-100 mb-1.5">
              CV Preprocessing
            </h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Hough deskewing, bilateral ink denoising, adaptive thresholding & line inpainting.
            </p>
          </MagicCard>

          <MagicCard
            gradientColor="#6366f1"
            gradientSize={180}
            gradientOpacity={0.25}
            className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-5 backdrop-blur-sm"
          >
            <div className="w-9 h-9 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400 mb-3">
              <Cpu className="w-5 h-5" />
            </div>
            <h4 className="text-sm font-bold text-slate-100 mb-1.5">
              RAG Template Match
            </h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              MiniLM-L6 dense embeddings classify diagram semantics via cosine similarity search.
            </p>
          </MagicCard>

          <MagicCard
            gradientColor="#a855f7"
            gradientSize={180}
            gradientOpacity={0.25}
            className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-5 backdrop-blur-sm"
          >
            <div className="w-9 h-9 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400 mb-3">
              <RefreshCw className="w-5 h-5" />
            </div>
            <h4 className="text-sm font-bold text-slate-100 mb-1.5">
              Dual Self-Correction
            </h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Autonomous multi-turn retry loops for both VLM schema and LaTeX syntax errors.
            </p>
          </MagicCard>
        </div>
      </BlurFade>
    </div>
  );
}

export default UploadForm;

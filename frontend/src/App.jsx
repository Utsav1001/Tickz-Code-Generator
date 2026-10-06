import React, { useState } from 'react';
import { usePollJob } from './hooks/usePollJob';
import { ResultView } from './components/ResultView';
import { UploadForm } from './components/UploadForm';
import { BorderBeam } from './components/ui/border-beam';
import { PulsatingButton } from './components/ui/pulsating-button';
import { BlurFade } from './components/ui/blur-fade';
import { Terminal, Cpu, CheckCircle } from 'lucide-react';
import './App.css';

export function App() {
  const [activeJobId, setActiveJobId] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [derulingEnabled, setDerulingEnabled] = useState(true);

  // Hook for 2s polling
  const { job, loading: isPolling, isDone, isReview } = usePollJob(activeJobId, !!activeJobId);

  const handleFileUpload = async (file) => {
    if (!file) return;
    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      // 1. Upload & Preprocess & Extract Structure
      const uploadRes = await fetch(`/upload?deruling=${derulingEnabled}&extract=true`, {
        method: 'POST',
        body: formData,
      });

      if (!uploadRes.ok) {
        const errData = await uploadRes.json().catch(() => ({}));
        throw new Error(errData.detail || `Upload failed (HTTP ${uploadRes.status})`);
      }

      const uploadData = await uploadRes.json();
      const jobId = uploadData.job_id;
      setActiveJobId(jobId);

      // 2. Trigger Template Matching
      await fetch(`/jobs/${jobId}/match`);

      // 3. Trigger TikZ Generation
      await fetch(`/jobs/${jobId}/generate`);

      // 4. Trigger LaTeX Compilation
      await fetch(`/jobs/${jobId}/compile`, { method: 'POST' });

    } catch (err) {
      setUploadError(err.message);
    } finally {
      setIsUploading(false);
    }
  };

  const handleReset = () => {
    setActiveJobId(null);
    setUploadError(null);
  };

  return (
    <div className="app-root min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Navbar with subtle blur and animated badge */}
      <nav className="navbar flex justify-between items-center px-8 py-4 border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md sticky top-0 z-50">
        <div className="nav-brand flex items-center gap-3">
          <span className="text-2xl">📐</span>
          <span className="text-lg font-bold tracking-tight bg-gradient-to-r from-sky-400 to-indigo-400 bg-clip-text text-transparent">
            Sketch2TikZ
          </span>
          <div className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border border-sky-500/20 bg-sky-500/10 text-[11px] font-semibold text-sky-400">
            <span className="w-1.5 h-1.5 rounded-full bg-sky-400 animate-pulse"></span>
            v1.0 &bull; OpenTikZ Verified
          </div>
        </div>
        <div className="nav-links flex gap-4 text-xs font-medium text-slate-400">
          <a
            href="https://github.com/Utsav1001/Tickz-Code-Generator"
            target="_blank"
            rel="noreferrer"
            className="hover:text-slate-200 transition-colors"
          >
            GitHub Repository ↗
          </a>
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="main-content flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-8">
        {!activeJobId ? (
          <UploadForm
            onUpload={handleFileUpload}
            isUploading={isUploading}
            uploadError={uploadError}
            derulingEnabled={derulingEnabled}
            setDerulingEnabled={setDerulingEnabled}
          />
        ) : (
          /* Processing State or Result View */
          <div className="active-job-view">
            {!isDone && !isReview && (
              <BlurFade duration={0.4}>
                <div className="max-w-xl mx-auto mt-12">
                  <div className="relative rounded-2xl border border-slate-800 bg-slate-900/80 p-8 text-center shadow-2xl backdrop-blur-md overflow-hidden">
                    <BorderBeam size={160} duration={8} colorFrom="#38bdf8" colorTo="#a855f7" borderWidth={2} />

                    <div className="flex justify-center mb-6">
                      <PulsatingButton
                        pulseColor="rgba(56, 189, 248, 0.4)"
                        duration="1.8s"
                        distance="12px"
                        className="bg-sky-500/20 border border-sky-400/40 text-sky-300 font-semibold text-xs px-5 py-2.5 rounded-full cursor-default pointer-events-none shadow-lg"
                      >
                        <span className="flex items-center gap-2">
                          <Cpu className="w-4 h-4 animate-spin text-sky-400" />
                          Synthesizing Standalone TikZ
                        </span>
                      </PulsatingButton>
                    </div>

                    <h3 className="text-xl font-bold text-slate-100 mb-2">
                      Compiling Diagram Topology...
                    </h3>
                    <p className="text-xs text-slate-400 max-w-md mx-auto leading-relaxed mb-6">
                      Processing sketch &bull; Groq VLM graph extraction &bull; pgvector design matching &bull; TeX Live compilation
                    </p>

                    {/* Stage status indicator */}
                    <div className="bg-slate-950/60 border border-slate-800/80 rounded-xl p-4 text-left text-xs space-y-2.5 font-mono">
                      <div className="flex items-center justify-between text-slate-300">
                        <span className="flex items-center gap-2">
                          <CheckCircle className="w-3.5 h-3.5 text-emerald-400" />
                          [1] OpenCV Deruling & Contrast Inpainting
                        </span>
                        <span className="text-emerald-400 text-[10px]">DONE</span>
                      </div>
                      <div className="flex items-center justify-between text-sky-300">
                        <span className="flex items-center gap-2">
                          <span className="w-2 h-2 rounded-full bg-sky-400 animate-ping"></span>
                          [2] Vision Graph & Coordinate Extraction
                        </span>
                        <span className="text-sky-400 text-[10px]">ACTIVE</span>
                      </div>
                      <div className="flex items-center justify-between text-slate-500">
                        <span className="flex items-center gap-2">
                          <Terminal className="w-3.5 h-3.5 text-slate-600" />
                          [3] Okabe-Ito Parameterized TikZ Synthesis
                        </span>
                        <span className="text-[10px]">PENDING</span>
                      </div>
                    </div>

                    <p className="text-[11px] text-slate-500 mt-4">
                      Job ID: <code className="text-slate-400">{activeJobId}</code> (polling every 2s)
                    </p>
                  </div>
                </div>
              </BlurFade>
            )}

            {job && (isDone || isReview) && (
              <ResultView job={job} onReset={handleReset} />
            )}
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer text-center py-6 text-xs text-slate-500 border-t border-slate-900">
        <p>Sketch2TikZ &bull; Parametric OpenTikZ templates under CC0-1.0 & MIT licenses.</p>
      </footer>
    </div>
  );
}

export default App;

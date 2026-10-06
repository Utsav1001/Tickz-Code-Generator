import React, { useState, useEffect } from 'react';
import { usePollJob } from './hooks/usePollJob';
import { ResultView } from './components/ResultView';
import { UploadForm } from './components/UploadForm';
import { BorderBeam } from './components/ui/border-beam';
import { PulsatingButton } from './components/ui/pulsating-button';
import { BlurFade } from './components/ui/blur-fade';
import { Terminal, Cpu, CheckCircle, Sun, Moon, GitFork } from 'lucide-react';
import './App.css';

export function App() {
  const [activeJobId, setActiveJobId] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [derulingEnabled, setDerulingEnabled] = useState(true);

  // Theme Management (Dark mode default with localStorage persistence)
  const [theme, setTheme] = useState(() => {
    return localStorage.getItem('sketch2tikz-theme') || 'dark';
  });

  useEffect(() => {
    localStorage.setItem('sketch2tikz-theme', theme);
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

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
    <div className="app-root min-h-screen flex flex-col font-sans transition-colors duration-200">
      {/* Top Navbar */}
      <nav className="navbar">
        <div className="nav-brand">
          <span className="text-xl">📐</span>
          <span className="brand-name font-mono font-semibold">
            Sketch2TikZ
          </span>
          <span className="brand-badge hidden sm:inline-block">
            OpenTikZ &bull; pgvector
          </span>
        </div>

        <div className="nav-links">
          {/* Dark / Light Mode Switcher */}
          <button
            type="button"
            className="theme-toggle-btn"
            onClick={toggleTheme}
            title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          >
            {theme === 'dark' ? (
              <Sun className="w-4 h-4 text-amber-400" />
            ) : (
              <Moon className="w-4 h-4 text-slate-700" />
            )}
          </button>

          <a
            href="https://github.com/Utsav1001/Tickz-Code-Generator"
            target="_blank"
            rel="noreferrer"
            className="nav-link flex items-center gap-1.5"
          >
            <GitFork className="w-3.5 h-3.5" />
            <span>GitHub</span>
          </a>
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="main-content">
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
              <BlurFade duration={0.35}>
                <div className="max-w-lg mx-auto mt-10">
                  <div className="card p-7 text-center relative overflow-hidden backdrop-blur-sm">
                    <BorderBeam size={140} duration={8} colorFrom="#38bdf8" colorTo="#818cf8" borderWidth={1.5} />

                    <div className="flex justify-center mb-5">
                      <PulsatingButton
                        pulseColor="rgba(56, 189, 248, 0.35)"
                        duration="1.6s"
                        distance="10px"
                        className="bg-sky-500/15 border border-sky-500/30 text-sky-400 dark:text-sky-300 font-semibold text-xs px-4 py-2 rounded-full cursor-default pointer-events-none"
                      >
                        <span className="flex items-center gap-2">
                          <Cpu className="w-3.5 h-3.5 animate-spin text-sky-400" />
                          Autonomous Compilation Engine
                        </span>
                      </PulsatingButton>
                    </div>

                    <h3 className="text-base font-bold text-slate-900 dark:text-slate-100 mb-1.5">
                      Compiling Diagram Topology
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto leading-relaxed mb-6 font-mono">
                      Running OpenCV &bull; Groq VLM extraction &bull; pgvector matching &bull; TeX Live
                    </p>

                    {/* Step-by-Step Progress Pipeline */}
                    <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 p-4 text-left text-xs space-y-2.5 font-mono">
                      <div className="flex items-center justify-between text-slate-700 dark:text-slate-300">
                        <span className="flex items-center gap-2">
                          <CheckCircle className="w-3.5 h-3.5 text-emerald-500 dark:text-emerald-400" />
                          [1] OpenCV Deruling & Inpainting
                        </span>
                        <span className="text-emerald-500 dark:text-emerald-400 text-[10px]">DONE</span>
                      </div>
                      <div className="flex items-center justify-between text-sky-600 dark:text-sky-300">
                        <span className="flex items-center gap-2">
                          <span className="w-2 h-2 rounded-full bg-sky-500 animate-ping"></span>
                          [2] Vision Graph & Coordinate Extraction
                        </span>
                        <span className="text-sky-500 text-[10px]">ACTIVE</span>
                      </div>
                      <div className="flex items-center justify-between text-slate-400 dark:text-slate-600">
                        <span className="flex items-center gap-2">
                          <Terminal className="w-3.5 h-3.5" />
                          [3] Okabe-Ito Parameterized TikZ Synthesis
                        </span>
                        <span className="text-[10px]">PENDING</span>
                      </div>
                    </div>

                    <p className="text-[10.5px] text-slate-400 mt-4 font-mono">
                      Job: <code>{activeJobId}</code>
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
    </div>
  );
}

export default App;

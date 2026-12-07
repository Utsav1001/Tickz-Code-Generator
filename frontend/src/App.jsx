import React, { useState, useEffect, useCallback } from 'react';
import { usePollJob } from './hooks/usePollJob';
import { ResultView } from './components/ResultView';
import { UploadForm } from './components/UploadForm';
import { LoadingAnimation } from './components/LoadingAnimation';
import { ToastContainer } from './components/Toast';
import { BlurFade } from './components/ui/blur-fade';
import { Sun, Moon, GitFork } from 'lucide-react';
import './App.css';

export function App() {
  const [activeJobId, setActiveJobId] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('job_id') || null;
    }
    return null;
  });
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [derulingEnabled, setDerulingEnabled] = useState(true);
  const [toasts, setToasts] = useState([]);

  // Toast Notification System
  const addToast = useCallback((title, message, type = 'error') => {
    const id = `${Date.now()}_${Math.random().toString(36).substring(2, 6)}`;
    setToasts((prev) => [...prev, { id, title, message, type }]);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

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

  // Snappy 1.2s polling during live pipeline execution
  const { job, loading: isPolling, isDone, isReview } = usePollJob(activeJobId, !!activeJobId, 1200);

  const handleFileUpload = async (file) => {
    if (!file) return;

    // Validate client-side file size and format before dispatching
    if (file.size > 25 * 1024 * 1024) {
      addToast('File Too Large', 'Please upload an image smaller than 25 MB.', 'error');
      return;
    }

    // Generate client job UUID upfront so live tracker activates immediately
    const clientJobId = (typeof crypto !== 'undefined' && crypto.randomUUID)
      ? crypto.randomUUID()
      : `job_${Date.now()}`;

    setActiveJobId(clientJobId);
    setIsUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      // 1. Upload & Preprocess & Extract Structure (tracks: upload, preprocess, vlm_extract)
      const uploadRes = await fetch(`/upload?job_id=${clientJobId}&deruling=${derulingEnabled}&extract=true`, {
        method: 'POST',
        body: formData,
      });

      if (!uploadRes.ok) {
        const errData = await uploadRes.json().catch(() => ({}));
        const msg = errData.detail || `Upload rejected by server (HTTP ${uploadRes.status})`;
        addToast('Upload Error', msg, 'error');
        throw new Error(msg);
      }

      const uploadData = await uploadRes.json();
      if (!uploadData.structure_extracted) {
        // VLM extraction failed; pipeline halts and displays VLM error view
        addToast(
          'Vision Extraction Warning',
          'VLM was unable to resolve topological shapes cleanly from this sketch.',
          'error'
        );
        return;
      }

      // 2. Trigger Template Matching (tracks: rag_match)
      const matchRes = await fetch(`/jobs/${clientJobId}/match`);
      if (!matchRes.ok) {
        const errData = await matchRes.json().catch(() => ({}));
        console.warn('Template matching warning:', errData);
      }

      // 3. Trigger TikZ Generation (tracks: generate)
      const genRes = await fetch(`/jobs/${clientJobId}/generate`);
      if (!genRes.ok) {
        const errData = await genRes.json().catch(() => ({}));
        console.warn('Generation warning:', errData);
      }

      // 4. Trigger LaTeX Compilation (tracks: compile, deliver)
      const compRes = await fetch(`/jobs/${clientJobId}/compile`, { method: 'POST' });
      if (!compRes.ok) {
        const errData = await compRes.json().catch(() => ({}));
        console.warn('Compilation warning:', errData);
      }

    } catch (err) {
      setUploadError(err.message);
      setActiveJobId(null);
    } finally {
      setIsUploading(false);
    }
  };

  const handleReset = () => {
    setActiveJobId(null);
    setUploadError(null);
    if (typeof window !== 'undefined' && window.history.pushState) {
      const url = new URL(window.location.href);
      url.searchParams.delete('job_id');
      window.history.pushState({}, '', url.pathname);
    }
  };

  const isFailed = job?.status === 'failed' || job?.stages?.vlm_extract?.status === 'failed';

  return (
    <div className="app-root min-h-screen flex flex-col font-sans transition-colors duration-200">
      {/* Toast Notification Layer */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />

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

      {/* Main Content Area with Smooth Page Transition */}
      <main className="main-content">
        {!activeJobId ? (
          <BlurFade key="upload-view" duration={0.35} blur="4px">
            <UploadForm
              onUpload={handleFileUpload}
              isUploading={isUploading}
              uploadError={uploadError}
              derulingEnabled={derulingEnabled}
              setDerulingEnabled={setDerulingEnabled}
            />
          </BlurFade>
        ) : (
          /* Live Processing State or Result View */
          <div className="active-job-view">
            {!isDone && !isReview && !isFailed && (
              <LoadingAnimation onCancel={handleReset} />
            )}

            {job && job.job_id === activeJobId && (isDone || isReview || isFailed) && (
              <BlurFade key={`result-view-${job.job_id}`} duration={0.35} blur="4px">
                <ResultView
                  key={job.job_id}
                  job={job}
                  onReset={handleReset}
                  onError={(msg) => addToast('Download Issue', msg, 'error')}
                />
              </BlurFade>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;

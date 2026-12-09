import React, { useState, useEffect, useCallback } from 'react';
import { usePollJob } from './hooks/usePollJob';
import { ResultView } from './components/ResultView';
import { UploadForm } from './components/UploadForm';
import { LoadingAnimation } from './components/LoadingAnimation';
import { ToastContainer } from './components/Toast';
import { VisualEditorPage } from './pages/VisualEditorPage';
import { BlurFade } from './components/ui/blur-fade';
import { Sun, Moon, GitFork, HelpCircle, Mail, X } from 'lucide-react';
import './App.css';

export function App() {
  const [editorJobId, setEditorJobId] = useState(() => {
    if (typeof window !== 'undefined') {
      const m = window.location.pathname.match(/^\/editor\/([^/]+)/);
      return m ? decodeURIComponent(m[1]) : null;
    }
    return null;
  });

  const [activeJobId, setActiveJobId] = useState(() => {
    if (typeof window !== 'undefined') {
      const m = window.location.pathname.match(/^\/editor\/([^/]+)/);
      if (m) return decodeURIComponent(m[1]);
      const params = new URLSearchParams(window.location.search);
      return params.get('job_id') || null;
    }
    return null;
  });

  useEffect(() => {
    const onPop = () => {
      const m = window.location.pathname.match(/^\/editor\/([^/]+)/);
      if (m) {
        const jid = decodeURIComponent(m[1]);
        setEditorJobId(jid);
        setActiveJobId(jid);
      } else {
        setEditorJobId(null);
        const params = new URLSearchParams(window.location.search);
        setActiveJobId(params.get('job_id') || null);
      }
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const openEditor = useCallback((jid) => {
    setEditorJobId(jid);
    setActiveJobId(jid);
    window.history.pushState({}, '', `/editor/${encodeURIComponent(jid)}`);
  }, []);

  const closeEditor = useCallback((jid) => {
    setEditorJobId(null);
    if (!jid || jid === 'scratch' || jid.startsWith('scratch-')) {
      setActiveJobId(null);
      window.history.pushState({}, '', '/');
    } else {
      setActiveJobId(jid);
      window.history.pushState({}, '', `/?job_id=${encodeURIComponent(jid)}`);
    }
  }, []);

  const [isOpeningEditor, setIsOpeningEditor] = useState(false);
  const openStandaloneEditor = useCallback(async () => {
    if (isOpeningEditor) return;
    setIsOpeningEditor(true);
    try {
      const res = await fetch('/jobs/scratch', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        if (data?.job_id) {
          openEditor(data.job_id);
          return;
        }
      }
      openEditor('scratch');
    } catch {
      openEditor('scratch');
    } finally {
      setIsOpeningEditor(false);
    }
  }, [isOpeningEditor, openEditor]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [derulingMode, setDerulingMode] = useState('auto');
  const [toasts, setToasts] = useState([]);
  const [activeModal, setActiveModal] = useState(null); // 'guide' | 'contact' | null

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
      const uploadRes = await fetch(`/upload?job_id=${clientJobId}&deruling_mode=${derulingMode}&extract=true`, {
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
          'Diagram Parse Warning',
          'Could not isolate shapes cleanly from this sketch.',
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
      <nav className="navbar sticky top-0 z-40 backdrop-blur-md bg-white/80 dark:bg-slate-950/80 border-b border-slate-200/80 dark:border-slate-800/80">
        <button
          type="button"
          onClick={() => {
            setEditorJobId(null);
            setActiveJobId(null);
            setUploadError(null);
            if (typeof window !== 'undefined' && window.history.pushState) {
              window.history.pushState({}, '', '/');
            }
          }}
          className="nav-brand cursor-pointer hover:opacity-85 transition-opacity bg-transparent border-0 p-0 text-left"
          title="Back to main page"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-sky-500 to-indigo-600 flex items-center justify-center text-white shadow-sm shadow-sky-500/20">
            <span className="text-sm font-bold font-mono">T₂</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="brand-name font-mono font-bold tracking-tight text-slate-900 dark:text-white">
              Sketch2TikZ
            </span>
          </div>
        </button>

        <div className="nav-links flex items-center gap-2 sm:gap-3">
          <button
            type="button"
            onClick={() => setActiveModal('guide')}
            className="nav-link inline-flex items-center gap-1.5 text-xs font-medium text-zinc-600 dark:text-zinc-300 hover:text-zinc-950 dark:hover:text-white px-2.5 py-1.5 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800/70 transition-colors"
          >
            <HelpCircle className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Guide</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveModal('contact')}
            className="nav-link inline-flex items-center gap-1.5 text-xs font-medium text-zinc-600 dark:text-zinc-300 hover:text-zinc-950 dark:hover:text-white px-2.5 py-1.5 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800/70 transition-colors"
          >
            <Mail className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Contact</span>
          </button>

          {/* Dark / Light Mode Switcher */}
          <button
            type="button"
            className="theme-toggle-btn"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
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
      {editorJobId ? (
        <VisualEditorPage jobId={editorJobId} theme={theme} onBack={() => closeEditor(editorJobId)} />
      ) : (
      <main className="main-content">
        {!activeJobId ? (
          <BlurFade key="upload-view" duration={0.35} blur="4px">
            <UploadForm
              onUpload={handleFileUpload}
              isUploading={isUploading}
              uploadError={uploadError}
              derulingMode={derulingMode}
              setDerulingMode={setDerulingMode}
              onOpenEditor={openStandaloneEditor}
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
                  onEdit={() => openEditor(job.job_id)}
                  onError={(msg) => addToast('Download Issue', msg, 'error')}
                />
              </BlurFade>
            )}
          </div>
        )}
      </main>
      )}

      {/* Clean SaaS Footer */}
      <footer className="mt-auto border-t border-zinc-200/80 dark:border-white/[0.08] bg-white/60 dark:bg-zinc-950/60 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-3 text-xs text-zinc-500 dark:text-zinc-400">
          <span className="font-medium text-zinc-700 dark:text-zinc-300">
            Sketch2TikZ &bull; LaTeX TikZ &amp; Vector SVG Converter
          </span>
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => setActiveModal('guide')}
              className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors"
            >
              Quick Guide
            </button>
            <button
              type="button"
              onClick={() => setActiveModal('contact')}
              className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors"
            >
              Contact
            </button>
            <a
              href="https://github.com/Utsav1001/Tickz-Code-Generator/issues"
              target="_blank"
              rel="noreferrer"
              className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors"
            >
              Report Issue
            </a>
            <a
              href="https://github.com/Utsav1001/Tickz-Code-Generator"
              target="_blank"
              rel="noreferrer"
              className="hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors"
            >
              GitHub
            </a>
          </div>
        </div>
      </footer>

      {/* Guide / Contact Modal */}
      {activeModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4"
          onClick={() => setActiveModal(null)}
        >
          <div
            className="w-full max-w-lg max-h-[85vh] overflow-y-auto rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                {activeModal === 'guide' ? 'Quick Guide & Shortcuts' : 'Contact & Support'}
              </h3>
              <button
                type="button"
                onClick={() => setActiveModal(null)}
                aria-label="Close modal"
                className="p-1 rounded-md text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {activeModal === 'guide' ? (
              <div className="space-y-4 text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed">
                <div className="space-y-1.5">
                  <h4 className="font-semibold text-zinc-900 dark:text-zinc-100">1. Sketch Upload &amp; Code Editor</h4>
                  <p>
                    <strong>Ruling Removal:</strong> Leave on <em>Auto</em> to clean lined notebook photos while keeping plain diagrams untouched.
                  </p>
                  <p>
                    <strong>TikZ Code Shortcut:</strong> Press <code className="px-1.5 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Ctrl+Enter</code> in the Monaco TikZ Editor to recompile, and scroll/drag on the SVG Preview to zoom and pan.
                  </p>
                </div>

                <div className="space-y-1.5 pt-2 border-t border-zinc-200 dark:border-white/10">
                  <h4 className="font-semibold text-zinc-900 dark:text-zinc-100">2. Visual Diagram Editor (Beta)</h4>
                  <p>
                    <strong>Nodes:</strong> Click any shape symbol on the left palette to add it. Double-click a node to rename it, or drag its corner handles to resize.
                  </p>
                  <p>
                    <strong>Arrows:</strong> Drag from one node&apos;s purple handle to another to connect. Click any arrow to edit its label, switch between one-way (<code className="font-mono">&rarr;</code>), flip (<code className="font-mono">&#8644;</code>), or bidirectional (<code className="font-mono">&harr;</code>), and change routing or anchor sides.
                  </p>
                  <p>
                    <strong>Shortcuts:</strong> <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Ctrl+Z</code> / <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Ctrl+Shift+Z</code> (undo/redo), <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Ctrl+C</code> / <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Ctrl+V</code>, <code className="px-1 py-0.5 rounded bg-zinc-100 dark:bg-zinc-800 font-mono">Delete</code>, and the bottom-left lock button to freeze edits.
                  </p>
                </div>

                <div className="space-y-1.5 pt-2 border-t border-zinc-200 dark:border-white/10">
                  <h4 className="font-semibold text-zinc-900 dark:text-zinc-100">3. Function Plot Editor (Beta)</h4>
                  <p>
                    Switch to <strong>Function Plot</strong> in the editor toolbar to edit math expressions (e.g., <code className="font-mono">x^2</code>, <code className="font-mono">sin(x)</code>, <code className="font-mono">x*ln(x)</code>, <code className="font-mono">exp(x)</code>), axis ranges, labels, grid/legend, and marked points. Click <strong>Preview Compile</strong> to render and <strong>Download</strong> to export <code className="font-mono">.svg</code>, <code className="font-mono">.png</code>, <code className="font-mono">.pdf</code>, or <code className="font-mono">.tex</code>.
                  </p>
                </div>
              </div>
            ) : (
              <div className="space-y-3 text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed">
                <p>
                  Have a bug report, feature request, or diagram sample that did not convert cleanly?
                </p>
                <div className="flex flex-col gap-2 pt-1">
                  <a
                    href="https://github.com/Utsav1001/Tickz-Code-Generator/issues/new"
                    target="_blank"
                    rel="noreferrer"
                    className="px-3.5 py-2 rounded-lg bg-zinc-900 dark:bg-white text-white dark:text-zinc-900 font-medium text-center hover:opacity-90 transition-opacity"
                  >
                    Open an Issue on GitHub
                  </a>
                  <a
                    href="https://github.com/Utsav1001/Tickz-Code-Generator"
                    target="_blank"
                    rel="noreferrer"
                    className="px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-white/10 text-center hover:bg-zinc-50 dark:hover:bg-zinc-800 transition-colors"
                  >
                    View Repository
                  </a>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default App;

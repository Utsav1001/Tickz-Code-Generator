import React, { useState, useEffect, useRef, useCallback } from 'react';
import Editor from '@monaco-editor/react';
import { BlurFade } from '@/components/ui/blur-fade';
import {
  Check,
  Copy,
  Download,
  Code,
  FileText,
  Image as ImageIcon,
  Camera,
  Layers,
  AlertTriangle,
  AlertCircle,
  HelpCircle,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  Play,
  Loader2,
  FileQuestion,
  Columns,
  LineChart,
  GitFork,
  ZoomIn,
  ZoomOut,
  Pencil
} from 'lucide-react';

// Helper to convert SVG content or URL to a high-resolution PNG using HTML5 Canvas
export function downloadSvgAsPng(svgContent, svgUrl, filename) {
  return new Promise((resolve, reject) => {
    const processMarkup = (markup) => {
      let cleaned = markup;
      if (!cleaned.includes('xmlns="http://www.w3.org/2000/svg"')) {
        cleaned = cleaned.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
      }
      const svgBlob = new Blob([cleaned], { type: 'image/svg+xml;charset=utf-8' });
      const blobUrl = URL.createObjectURL(svgBlob);
      const img = new Image();

      img.onload = () => {
        try {
          const scale = 2;
          const width = (img.naturalWidth || 600) * scale;
          const height = (img.naturalHeight || 800) * scale;

          const canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');

          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, width, height);
          ctx.drawImage(img, 0, 0, width, height);

          URL.revokeObjectURL(blobUrl);

          canvas.toBlob((pngBlob) => {
            if (!pngBlob) {
              reject(new Error('Canvas PNG generation failed'));
              return;
            }
            const pngUrl = URL.createObjectURL(pngBlob);
            const a = document.createElement('a');
            a.href = pngUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(pngUrl);
            resolve();
          }, 'image/png');
        } catch (err) {
          URL.revokeObjectURL(blobUrl);
          reject(err);
        }
      };

      img.onerror = (e) => {
        URL.revokeObjectURL(blobUrl);
        reject(e);
      };

      img.src = blobUrl;
    };

    if (svgContent) {
      processMarkup(svgContent);
    } else if (svgUrl) {
      fetch(svgUrl)
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          return res.text();
        })
        .then(processMarkup)
        .catch(reject);
    } else {
      reject(new Error('No SVG source available'));
    }
  });
}

/**
 * Empty State: Displayed when results view is mounted before any job is uploaded.
 */
export function ResultEmptyState({ onReset }) {
  return (
    <BlurFade duration={0.35} blur="4px">
      <div className="max-w-xl mx-auto my-12 p-8 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 shadow-lg text-center backdrop-blur-sm">
        <div className="w-14 h-14 mx-auto mb-4 rounded-2xl bg-sky-50 dark:bg-sky-950/60 border border-sky-200 dark:border-sky-800 flex items-center justify-center text-sky-600 dark:text-sky-400 shadow-sm">
          <FileQuestion className="w-7 h-7" />
        </div>
        <h2 className="text-lg font-bold text-slate-900 dark:text-slate-100 mb-1.5">
          No Diagram Compiled Yet
        </h2>
        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed mb-6 font-mono">
          Upload a hand-drawn diagram sketch or whiteboard photo to run image cleanup, shape and connector mapping, and standalone LaTeX TikZ compilation.
        </p>
        <button
          type="button"
          onClick={onReset}
          className="btn btn-primary px-5 py-2.5 text-xs font-semibold shadow-md active:scale-95 inline-flex items-center gap-2"
        >
          <span>+ Upload New Sketch</span>
        </button>
      </div>
    </BlurFade>
  );
}

/**
 * Skeleton State: Displayed while job status is processing.
 */
export function ResultSkeletonState({ job, onReset }) {
  return (
    <BlurFade duration={0.3} blur="4px">
      <div className="result-container flex flex-col gap-5 w-full max-w-[1560px] mx-auto">
        <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/70 dark:bg-slate-900/60 shadow-sm flex items-center justify-between animate-pulse">
          <div className="space-y-2">
            <div className="h-4 w-48 bg-slate-200 dark:bg-slate-800 rounded"></div>
            <div className="h-3 w-72 bg-slate-100 dark:bg-slate-800/60 rounded"></div>
          </div>
          <div className="flex gap-2">
            <div className="h-8 w-24 bg-slate-200 dark:bg-slate-800 rounded-lg"></div>
            <div className="h-8 w-24 bg-slate-200 dark:bg-slate-800 rounded-lg"></div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 p-4 min-h-[380px] flex flex-col justify-between animate-pulse">
            <div className="h-4 w-32 bg-slate-200 dark:bg-slate-800 rounded"></div>
            <div className="flex-1 my-4 border border-dashed border-slate-200 dark:border-slate-800 rounded-lg flex items-center justify-center">
              <div className="text-center space-y-2 text-slate-400 text-xs font-mono">
                <Camera className="w-8 h-8 mx-auto opacity-40 animate-pulse" />
                <p>Ingesting photograph & preprocessing...</p>
              </div>
            </div>
            <div className="h-3 w-40 bg-slate-100 dark:bg-slate-800/60 rounded"></div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 p-4 min-h-[380px] flex flex-col justify-between animate-pulse">
            <div className="flex justify-between items-center">
              <div className="h-4 w-40 bg-slate-200 dark:bg-slate-800 rounded"></div>
              <div className="h-6 w-28 bg-slate-200 dark:bg-slate-800 rounded"></div>
            </div>
            <div className="flex-1 my-4 border border-dashed border-slate-200 dark:border-slate-800 rounded-lg flex items-center justify-center">
              <div className="text-center space-y-2 text-slate-400 text-xs font-mono">
                <Code className="w-8 h-8 mx-auto opacity-40 animate-spin text-sky-500" />
                <p>Generating vector preview and LaTeX source...</p>
              </div>
            </div>
            <div className="h-3 w-48 bg-slate-100 dark:bg-slate-800/60 rounded"></div>
          </div>
        </div>
      </div>
    </BlurFade>
  );
}

/**
 * Dedicated VLM Extraction Failure State
 */
export function VlmErrorState({ job, onReset }) {
  const vlmError =
    job?.metadata?.vlm_error ||
    job?.stages?.vlm_extract?.error ||
    'Unable to detect diagram shapes or connectors from the uploaded image.';
  const retries =
    job?.stages?.vlm_extract?.retries || job?.metadata?.vlm_retries || 0;

  return (
    <BlurFade duration={0.35} blur="4px">
      <div className="result-container flex flex-col gap-5 max-w-4xl mx-auto my-4">
        <div className="p-6 rounded-2xl border border-rose-300 dark:border-rose-900/60 bg-rose-50/70 dark:bg-rose-950/30 text-rose-950 dark:text-rose-100 shadow-sm backdrop-blur-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3.5">
              <div className="w-10 h-10 rounded-xl bg-rose-100 dark:bg-rose-900/60 border border-rose-300 dark:border-rose-800 flex items-center justify-center text-rose-600 dark:text-rose-400 flex-shrink-0 mt-0.5">
                <AlertCircle className="w-6 h-6" />
              </div>
              <div>
                <div className="flex items-center gap-2.5 flex-wrap">
                  <h3 className="text-base font-bold text-rose-900 dark:text-rose-100">
                    Diagram Parsing Incomplete
                  </h3>
                  <span className="px-2 py-0.5 rounded-full text-[10.5px] font-mono font-medium bg-rose-100 dark:bg-rose-900/80 text-rose-700 dark:text-rose-300 border border-rose-300 dark:border-rose-700">
                    PARSE ERROR
                  </span>
                  {retries > 0 && (
                    <span className="text-[10px] font-mono text-rose-600 dark:text-rose-400">
                      ({retries} retries exhausted)
                    </span>
                  )}
                </div>
                <p className="text-xs text-rose-700 dark:text-rose-300/90 mt-1 max-w-xl leading-relaxed">
                  Could not reliably isolate distinct shape boundaries, directional arrows, or readable text labels from this image.
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={onReset}
              className="btn btn-primary bg-rose-600 hover:bg-rose-700 text-white shadow-sm active:scale-95 text-xs px-4 py-2"
            >
              + Try Another Sketch
            </button>
          </div>

          {vlmError && (
            <div className="mt-4 p-3 rounded-lg bg-rose-100/60 dark:bg-slate-950/80 border border-rose-200 dark:border-rose-900/50 font-mono text-[11px] text-rose-800 dark:text-rose-300 overflow-x-auto">
              <span className="text-rose-500 font-semibold">&gt; Diagnostic: </span>
              {vlmError}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="card p-4 flex flex-col">
            <div className="card-header px-2 py-2 mb-3 bg-transparent border-none">
              <span className="card-title text-xs flex items-center gap-2">
                <Camera className="w-4 h-4 text-slate-500" />
                Uploaded Image Artifacts
              </span>
            </div>
            <div className="img-container flex-1 min-h-[260px] bg-slate-50 dark:bg-slate-950 rounded-lg border border-slate-200 dark:border-slate-800 p-2 flex items-center justify-center overflow-hidden">
              <img
                src={job?.cleaned_url || job?.original_url}
                alt="Uploaded sketch that failed VLM extraction"
                className="max-h-72 object-contain rounded"
              />
            </div>
          </div>

          <div className="card p-5 flex flex-col justify-between">
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-300 font-mono mb-3 flex items-center gap-2">
                <HelpCircle className="w-4 h-4 text-sky-500" />
                Sketch Quality Guidelines
              </h4>
              <ul className="space-y-3 text-xs text-slate-600 dark:text-slate-400">
                <li className="flex items-start gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-sky-500 mt-1.5 flex-shrink-0" />
                  <div>
                    <strong className="text-slate-800 dark:text-slate-200">High Contrast Ink:</strong> Use dark black or blue pen/marker on plain or ruled paper. Faint pencil strokes often fail OCR.
                  </div>
                </li>
                <li className="flex items-start gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-sky-500 mt-1.5 flex-shrink-0" />
                  <div>
                    <strong className="text-slate-800 dark:text-slate-200">Perpendicular Perspective:</strong> Photograph straight from above in even lighting without cast hand shadows.
                  </div>
                </li>
                <li className="flex items-start gap-2.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-sky-500 mt-1.5 flex-shrink-0" />
                  <div>
                    <strong className="text-slate-800 dark:text-slate-200">Distinct Connectors:</strong> Clearly connect arrow lines to shapes with visible arrowheads.
                  </div>
                </li>
              </ul>
            </div>

            <div className="pt-4 border-t border-slate-100 dark:border-slate-800 mt-4 flex items-center justify-between">
              <span className="text-[11px] font-mono text-slate-400">
                Job ID: <code>{(job?.job_id || '').slice(0, 8)}</code>
              </span>
              <button
                type="button"
                onClick={onReset}
                className="btn btn-secondary text-xs active:scale-95"
              >
                Upload New Image
              </button>
            </div>
          </div>
        </div>
      </div>
    </BlurFade>
  );
}

/**
 * Main Result View Component with Monaco LaTeX Editor & Interactive Sandbox Recompile
 */
export function ResultView({ job, onReset, onEdit, onError }) {
  if (!job) {
    return <ResultEmptyState onReset={onReset} />;
  }

  if (job.status === 'processing' && !job.tex_content && !job.svg_content) {
    return <ResultSkeletonState job={job} onReset={onReset} />;
  }

  const isVlmFailed =
    job.stages?.vlm_extract?.status === 'failed' ||
    (job.metadata?.vlm_error && !job.tex_content && !job.svg_content);

  if (isVlmFailed) {
    return <VlmErrorState job={job} onReset={onReset} />;
  }

  const isSuccess = job.status === 'done';
  const isReview = job.status === 'needs_manual_review' || job.stages?.compile?.status === 'failed';

  // Active view tab: 'split' | 'svg' | 'tex'
  const [activeTab, setActiveTab] = useState(isReview && !job.svg_content ? 'tex' : 'split');
  const [showCleaned, setShowCleaned] = useState(true);
  const [copied, setCopied] = useState(false);
  const [copiedLog, setCopiedLog] = useState(false);
  const [showFullErrorLog, setShowFullErrorLog] = useState(false);
  const [downloading, setDownloading] = useState(null);

  // LaTeX Source Code State
  const originalCode = job.original_tex || job.tex_content || '';
  const [code, setCode] = useState(job.tex_content || '');

  // Rendered Output Assets State (persists last successful render on error)
  const [svgContent, setSvgContent] = useState(job.svg_content || '');
  const [svgUrl, setSvgUrl] = useState(job.svg_url || '');
  const [pdfUrl, setPdfUrl] = useState(job.pdf_url || '');
  const [pngUrl, setPngUrl] = useState(job.png_url || '');

  // Recompilation & Error State
  const [isRecompiling, setIsRecompiling] = useState(false);
  const [compileError, setCompileError] = useState(null);
  const [compileSuccessMsg, setCompileSuccessMsg] = useState(null);
  const [showFullEditorError, setShowFullEditorError] = useState(false);
  const [svgZoom, setSvgZoom] = useState(1);
  const [svgPan, setSvgPan] = useState({ x: 0, y: 0 });
  const [isPanningSvg, setIsPanningSvg] = useState(false);
  const panStartRef = useRef({ x: 0, y: 0, panX: 0, panY: 0 });
  const [editorFontSize, setEditorFontSize] = useState(12.5);
  const [editorWordWrap, setEditorWordWrap] = useState(false);
  const [outerSplitPct, setOuterSplitPct] = useState(40);
  const [innerSplitPct, setInnerSplitPct] = useState(55);
  const outerGridRef = useRef(null);
  const innerSplitRef = useRef(null);

  // Monaco Editor References
  const editorRef = useRef(null);
  const monacoRef = useRef(null);
  const decorationsRef = useRef([]);

  // Detect dark theme dynamically
  const [isDarkMode, setIsDarkMode] = useState(() =>
    typeof document !== 'undefined' && document.documentElement.classList.contains('dark')
  );

  useEffect(() => {
    if (typeof document === 'undefined') return;
    const observer = new MutationObserver(() => {
      setIsDarkMode(document.documentElement.classList.contains('dark'));
    });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  // Sync state if job prop changes
  useEffect(() => {
    if (job?.tex_content) {
      setCode(job.tex_content);
    }
    if (job?.svg_content) {
      setSvgContent(job.svg_content);
    }
    if (job?.svg_url) {
      setSvgUrl(job.svg_url);
    }
    if (job?.pdf_url) {
      setPdfUrl(job.pdf_url);
    }
    if (job?.png_url) {
      setPngUrl(job.png_url);
    }
    setCompileError(null);
  }, [job?.job_id]);

  // Is code edited relative to original generated.tex?
  const isEdited = code.trim() !== originalCode.trim();

  // Highlight error line in Monaco
  const highlightErrorLine = useCallback((line, message) => {
    if (!editorRef.current || !monacoRef.current) return;
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    const model = editor.getModel();
    if (!model) return;

    const validLine = Math.min(Math.max(1, line || 1), model.getLineCount());
    const maxCol = model.getLineMaxColumn(validLine);

    // 1. Monaco Markers (red squiggly line and gutter alert)
    monaco.editor.setModelMarkers(model, 'latex-compiler', [
      {
        startLineNumber: validLine,
        startColumn: 1,
        endLineNumber: validLine,
        endColumn: maxCol,
        message: message || 'LaTeX compilation error',
        severity: monaco.MarkerSeverity.Error,
      },
    ]);

    // 2. Line decoration for clear visual highlighting
    decorationsRef.current = editor.deltaDecorations(decorationsRef.current, [
      {
        range: new monaco.Range(validLine, 1, validLine, maxCol),
        options: {
          isWholeLine: true,
          className: 'monaco-error-line-highlight',
          glyphMarginClassName: 'monaco-error-glyph',
        },
      },
    ]);

    editor.revealLineInCenter(validLine);
  }, []);

  // Register LaTeX / TikZ syntax highlighting before Monaco mounts
  const handleEditorWillMount = useCallback((monaco) => {
    if (!monaco.languages.getLanguages().some((l) => l.id === 'latex')) {
      monaco.languages.register({ id: 'latex' });
      monaco.languages.setMonarchTokensProvider('latex', {
        tokenizer: {
          root: [
            [/%.*$/, 'comment'],
            [/\\(begin|end|documentclass|usepackage|usetikzlibrary|definecolor|tikzstyle)\b/, 'keyword'],
            [/\\(node|draw|path|fill|coordinate|addplot|legend|axis)\b/, 'type.identifier'],
            [/\\[a-zA-Z@]+\*?/, 'keyword.other'],
            [/\$[^$]*\$/, 'string'],
            [/[{}]/, 'delimiter.curly'],
            [/[\[\]]/, 'delimiter.square'],
            [/[()]/, 'delimiter.parenthesis'],
            [/\b\d+(\.\d+)?(cm|pt|mm|em|ex)?\b/, 'number'],
            [/(--|\|-\|?|-\||<->|->|<-|=)/, 'operator'],
          ],
        },
      });
    }
  }, []);

  // Clear decorations and markers
  const clearDecorations = useCallback(() => {
    if (editorRef.current && monacoRef.current) {
      const model = editorRef.current.getModel();
      if (model) {
        monacoRef.current.editor.setModelMarkers(model, 'latex-compiler', []);
      }
      decorationsRef.current = editorRef.current.deltaDecorations(decorationsRef.current, []);
    }
  }, []);

  // Main Recompile Handler
  const handleRecompile = useCallback(async () => {
    if (isRecompiling || !job?.job_id) return;

    setIsRecompiling(true);
    setCompileError(null);
    clearDecorations();

    const startTime = performance.now();

    try {
      const res = await fetch(`/jobs/${job.job_id}/recompile`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ tex: code }),
      });

      const data = await res.json().catch(() => ({}));

      if (!res.ok || !data.success) {
        const errLine = data.line || null;
        const errMsg = data.error || `Compilation failed (HTTP ${res.status})`;
        const errLog = data.log || errMsg;

        setCompileError({
          line: errLine,
          message: errMsg,
          log: errLog,
        });

        if (errLine) {
          highlightErrorLine(errLine, errMsg);
        }
        return;
      }

      // Successful compilation: update previews & URLs, keep previous render on failure
      const elapsed = Math.round(performance.now() - startTime);
      setCompileSuccessMsg(`Compiled successfully in ${elapsed}ms`);
      setTimeout(() => setCompileSuccessMsg(null), 3000);

      if (data.svg_content) {
        setSvgContent(data.svg_content);
      }
      if (data.svg_url) {
        setSvgUrl(data.svg_url);
      }
      if (data.pdf_url) {
        setPdfUrl(data.pdf_url);
      }
      if (data.png_url) {
        setPngUrl(data.png_url);
      }
      clearDecorations();
    } catch (err) {
      setCompileError({
        line: null,
        message: err.message || 'Connection error contacting recompile endpoint.',
        log: String(err),
      });
    } finally {
      setIsRecompiling(false);
    }
  }, [code, isRecompiling, job?.job_id, clearDecorations, highlightErrorLine]);

  // Reset to original generated code
  const handleResetToGenerated = () => {
    setCode(originalCode);
    setCompileError(null);
    clearDecorations();
  };

  // Setup Monaco editor instance
  const handleEditorDidMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;

    // Register Ctrl+Enter / Cmd+Enter keybinding inside editor
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => {
      handleRecompile();
    });
  };

  // Global Ctrl+Enter handler
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        handleRecompile();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleRecompile]);

  const handleCopyCode = () => {
    if (code) {
      navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    }
  };

  const handleCopyLog = () => {
    const logText = compileError?.log || job.error_log;
    if (logText) {
      navigator.clipboard.writeText(logText);
      setCopiedLog(true);
      setTimeout(() => setCopiedLog(false), 2200);
    }
  };

  const handleDownload = async (fileType, filename) => {
    if (downloading) return;
    setDownloading(fileType);

    const safeFilename = filename || `diagram_${(job.job_id || 'result').slice(0, 8)}.${fileType}`;

    try {
      // 1. Direct download endpoint
      try {
        const response = await fetch(`/jobs/${job.job_id}/download/${fileType}`);
        if (response.ok) {
          const blob = await response.blob();
          const blobUrl = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = blobUrl;
          a.download = safeFilename;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(blobUrl);
          setDownloading(null);
          return;
        }
      } catch (endpointErr) {
        console.warn(`Dedicated download endpoint fallback for ${fileType}:`, endpointErr);
      }

      // 2. Client fallback for PNG
      if (fileType === 'png') {
        await downloadSvgAsPng(svgContent || job.svg_content, svgUrl || job.svg_url, safeFilename);
        setDownloading(null);
        return;
      }

      // 3. Fallback for SVG
      if (fileType === 'svg' && (svgContent || job.svg_content)) {
        const blob = new Blob([svgContent || job.svg_content], { type: 'image/svg+xml;charset=utf-8' });
        const blobUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(blobUrl);
        setDownloading(null);
        return;
      }

      // 4. Fallback for TeX
      if (fileType === 'tex' && code) {
        const blob = new Blob([code], { type: 'text/plain;charset=utf-8' });
        const blobUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = blobUrl;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(blobUrl);
        setDownloading(null);
        return;
      }

      throw new Error(`Unable to download ${fileType} artifact`);
    } catch (err) {
      console.error(`Download failed for ${fileType}:`, err);
      if (onError) {
        onError(`Could not download .${fileType} file: ${err.message}`);
      }
    } finally {
      setDownloading(null);
    }
  };

  const compileRetries =
    job.stages?.compile?.retries ||
    job.metadata?.compile_attempts ||
    3;

  return (
    <BlurFade duration={0.35} blur="6px">
      <div className="result-container flex flex-col gap-5 w-full max-w-[1560px] mx-auto">
        {/* Header Bar */}
        <header className="result-header">
          <div className="header-info">
            <div className="title-row flex items-center gap-2 flex-wrap">
              <h2 className="file-title">{job.filename || 'Diagram'}</h2>

              {isEdited && (
                <span className="badge-edited" title="Code differs from initial generated.tex">
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
                  edited
                </span>
              )}
            </div>
          </div>

          {/* Action Download / Export Buttons */}
          <div className="header-actions flex flex-wrap items-center gap-2">
            {onEdit && (
              <button
                type="button"
                className="btn btn-primary active:scale-95"
                onClick={onEdit}
                title="Open visual diagram editor"
              >
                <Pencil className="w-3.5 h-3.5" />
                <span>Edit</span>
                <span className="ml-0.5 px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide bg-white/20 text-white">
                  Beta
                </span>
              </button>
            )}

            <button
              className="btn btn-secondary active:scale-95"
              onClick={handleCopyCode}
              disabled={!code}
              title="Copy active LaTeX TikZ code to clipboard"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-500" />
                  <span className="text-emerald-500 font-medium">Copied!</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>Copy TikZ</span>
                </>
              )}
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('tex', `${job.job_id}.tex`)}
              disabled={!code}
              title="Download TikZ LaTeX source (.tex)"
            >
              <Code className="w-3.5 h-3.5" />
              <span>{downloading === 'tex' ? '...' : '.tex'}</span>
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('pdf', `${job.job_id}.pdf`)}
              disabled={!pdfUrl && !job.pdf_url}
              title="Download Standalone PDF (.pdf)"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>{downloading === 'pdf' ? '...' : '.pdf'}</span>
            </button>

            <button
              className="btn btn-outline active:scale-95"
              onClick={() => handleDownload('png', `${job.job_id}.png`)}
              disabled={!pngUrl && !svgContent && !svgUrl}
              title="Download High-Resolution Image (.png)"
            >
              <ImageIcon className="w-3.5 h-3.5" />
              <span>{downloading === 'png' ? '...' : '.png'}</span>
            </button>

            <button
              className="btn btn-primary active:scale-95"
              onClick={() => handleDownload('svg', `${job.job_id}.svg`)}
              disabled={!svgContent && !svgUrl}
              title="Download Scalable Vector Graphic (.svg)"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloading === 'svg' ? '...' : '⬇ .svg'}</span>
            </button>

            <button
              className="btn btn-new active:scale-95 font-medium"
              onClick={onReset}
            >
              + New Sketch
            </button>
          </div>
        </header>

        {/* Initial Pipeline Compilation Incomplete Banner (if compile pipeline originally failed) */}
        {isReview && !job.svg_content && (
          <div className="p-4 rounded-xl border border-amber-300 dark:border-amber-500/40 bg-amber-50/80 dark:bg-amber-950/25 text-amber-900 dark:text-amber-100 shadow-sm backdrop-blur-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="w-5 h-5 text-amber-600 mt-0.5 flex-shrink-0" />
                <div>
                  <h3 className="text-xs font-bold text-amber-900 dark:text-amber-100">
                    Automated Compilation Incomplete ({compileRetries}/3 retries)
                  </h3>
                  <p className="text-[11px] text-amber-800/90 dark:text-amber-200/80 mt-0.5 max-w-xl">
                    You can edit the synthesized TikZ code below, fix any package or syntax issues, and click <strong>Run</strong> to compile immediately.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Main Work Area: Resizable Left (Sketch) & Right (Output / Monaco Editor) */}
        <div
          ref={outerGridRef}
          className="flex flex-col lg:flex-row items-stretch gap-3 lg:gap-0 w-full"
        >
          {/* Left: Original / Cleaned Sketch Card */}
          <div
            className="card sketch-card flex flex-col w-full lg:w-[var(--left-pane)] lg:flex-shrink-0 min-w-0"
            style={{ '--left-pane': `${outerSplitPct}%` }}
          >
            <div className="card-header">
              <div className="card-title-group">
                <Camera className="w-4 h-4 text-sky-500" />
                <span className="card-title">Hand-Drawn Sketch</span>
              </div>
              <div className="card-actions flex items-center gap-2">
                {job.cleaned_url && (
                  <div className="pill-toggle">
                    <button
                      className={`toggle-btn ${!showCleaned ? 'active' : ''}`}
                      onClick={() => setShowCleaned(false)}
                    >
                      Raw Photo
                    </button>
                    <button
                      className={`toggle-btn ${showCleaned ? 'active' : ''}`}
                      onClick={() => setShowCleaned(true)}
                    >
                      Deskewed & Deruled
                    </button>
                  </div>
                )}
                <button
                  className="px-2.5 py-1 rounded-md bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px] font-medium border border-slate-200 dark:border-slate-700 transition-colors"
                  onClick={() =>
                    handleDownload(
                      showCleaned && job.cleaned_url ? 'cleaned' : 'original',
                      showCleaned ? `sketch_cleaned_${job.job_id}.png` : `sketch_raw_${job.job_id}.png`
                    )
                  }
                  title="Download sketch image"
                >
                  ⬇ Image
                </button>
              </div>
            </div>

            <div className="img-container flex-1">
              <img
                src={showCleaned && job.cleaned_url ? job.cleaned_url : job.original_url}
                alt="Hand-drawn diagram sketch"
                className="preview-img"
              />
            </div>
          </div>

          {/* Draggable Outer Split Divider (Sketch <-> Output) */}
          <div
            role="separator"
            aria-orientation="vertical"
            title="Drag left or right to resize panels"
            onMouseDown={(e) => {
              e.preventDefault();
              const container = outerGridRef.current;
              if (!container) return;
              const rect = container.getBoundingClientRect();
              const onMove = (ev) => {
                const pct = ((ev.clientX - rect.left) / Math.max(1, rect.width)) * 100;
                setOuterSplitPct(Math.min(72, Math.max(22, Math.round(pct))));
              };
              const onUp = () => {
                window.removeEventListener('mousemove', onMove);
                window.removeEventListener('mouseup', onUp);
              };
              window.addEventListener('mousemove', onMove);
              window.addEventListener('mouseup', onUp);
            }}
            className="hidden lg:flex w-3 flex-shrink-0 cursor-col-resize items-center justify-center group select-none"
          >
            <div className="w-1 h-12 rounded-full bg-zinc-300 dark:bg-zinc-700 group-hover:bg-indigo-500 transition-colors" />
          </div>

          {/* Right: Output / Editor Card */}
          <div className="card output-card flex flex-col flex-1 min-w-0">
            {/* View Mode Switcher Header */}
            <div className="card-header">
              <div className="card-title-group flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-500" />
                <span className="card-title">
                  {activeTab === 'svg' ? 'Rendered Vector SVG' : activeTab === 'tex' ? 'LaTeX TikZ Editor' : 'Live Editor & Preview'}
                </span>
                {isEdited && (
                  <span className="badge-edited text-[9px] py-0 px-1.5">edited</span>
                )}
              </div>

              {/* View Tabs: Split, SVG, TikZ Editor */}
              <div className="view-mode-tabs">
                <button
                  className={`tab-btn ${activeTab === 'split' ? 'active' : ''}`}
                  onClick={() => setActiveTab('split')}
                  title="Side-by-side Monaco code editor and live rendered preview"
                >
                  <Columns className="w-3 h-3 inline mr-1" />
                  Split View
                </button>
                <button
                  className={`tab-btn ${activeTab === 'svg' ? 'active' : ''}`}
                  onClick={() => setActiveTab('svg')}
                  disabled={!svgContent && !svgUrl}
                  title="Inspect full-sized rendered vector graphic"
                >
                  Vector SVG
                </button>
                <button
                  className={`tab-btn ${activeTab === 'tex' ? 'active' : ''}`}
                  onClick={() => setActiveTab('tex')}
                  title="Edit LaTeX TikZ source code"
                >
                  TikZ Editor
                </button>
              </div>
            </div>

            {/* Content Area */}
            <div className="output-content flex-1 flex flex-col min-h-0">
              {/* Tab 1: Full-Width Vector SVG View with Zoom & Pan Controls */}
              {activeTab === 'svg' && (
                <div className="w-full flex-1 flex flex-col p-3 gap-2 min-h-[440px]">
                  {(svgContent || svgUrl) && (
                    <div className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-slate-100/80 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 text-xs">
                      <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        Drag to adjust • Scroll or use buttons to zoom
                      </span>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => setSvgZoom((z) => Math.max(0.4, Number((z - 0.2).toFixed(2))))}
                          className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
                          title="Zoom Out"
                        >
                          <ZoomOut className="w-3.5 h-3.5" />
                        </button>
                        <span className="font-mono text-[11px] w-11 text-center text-slate-700 dark:text-slate-200">
                          {Math.round(svgZoom * 100)}%
                        </span>
                        <button
                          type="button"
                          onClick={() => setSvgZoom((z) => Math.min(3.0, Number((z + 0.2).toFixed(2))))}
                          className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
                          title="Zoom In"
                        >
                          <ZoomIn className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => { setSvgZoom(1); setSvgPan({ x: 0, y: 0 }); }}
                          className="ml-1 px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-mono text-[10.5px] text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700"
                          title="Reset zoom and position"
                        >
                          Reset
                        </button>
                      </div>
                    </div>
                  )}

                  {svgContent || svgUrl ? (
                    <div
                      className={`w-full flex-1 min-h-[380px] rounded-lg border border-slate-200/80 dark:border-slate-800 bg-white overflow-hidden flex items-center justify-center select-none ${
                        isPanningSvg ? 'cursor-grabbing' : 'cursor-grab'
                      }`}
                      onWheel={(e) => {
                        e.preventDefault();
                        const delta = e.deltaY < 0 ? 0.15 : -0.15;
                        setSvgZoom((z) => Math.min(3.0, Math.max(0.4, Number((z + delta).toFixed(2)))));
                      }}
                      onMouseDown={(e) => {
                        setIsPanningSvg(true);
                        panStartRef.current = { x: e.clientX, y: e.clientY, panX: svgPan.x, panY: svgPan.y };
                      }}
                      onMouseMove={(e) => {
                        if (!isPanningSvg) return;
                        setSvgPan({
                          x: panStartRef.current.panX + (e.clientX - panStartRef.current.x),
                          y: panStartRef.current.panY + (e.clientY - panStartRef.current.y),
                        });
                      }}
                      onMouseUp={() => setIsPanningSvg(false)}
                      onMouseLeave={() => setIsPanningSvg(false)}
                    >
                      <div
                        className="w-full h-full flex items-center justify-center"
                        style={{
                          transform: `translate(${svgPan.x}px, ${svgPan.y}px) scale(${svgZoom})`,
                          transformOrigin: 'center center',
                          transition: isPanningSvg ? 'none' : 'transform 120ms ease-out',
                        }}
                      >
                        {svgContent ? (
                          <div
                            className="rendered-svg-target w-full h-full flex items-center justify-center"
                            dangerouslySetInnerHTML={{ __html: svgContent }}
                          />
                        ) : (
                          <img src={svgUrl} alt="Rendered OpenTikZ SVG" className="preview-img pointer-events-none" />
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="p-8 text-center text-slate-400 text-xs font-mono">
                      <Code className="w-8 h-8 mx-auto mb-2 opacity-50" />
                      Vector preview unavailable. Switch to the TikZ Editor tab to compile.
                    </div>
                  )}
                </div>
              )}

              {/* Tab 2: TikZ Editor or Split View */}
              {(activeTab === 'tex' || activeTab === 'split') && (
                <div
                  ref={innerSplitRef}
                  className={`flex flex-1 ${activeTab === 'split' ? 'flex-col xl:flex-row gap-2 xl:gap-0' : 'flex-col'} p-2.5 overflow-hidden`}
                >
                  {/* Monaco Editor Shell */}
                  <div
                    className={`monaco-editor-shell ${activeTab === 'split' ? 'w-full xl:w-[var(--inner-left)] xl:flex-shrink-0 min-w-0' : 'w-full'}`}
                    style={activeTab === 'split' ? { '--inner-left': `${innerSplitPct}%` } : undefined}
                  >
                    {/* Editor Action Toolbar */}
                    <div className="monaco-toolbar">
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono font-semibold text-slate-700 dark:text-slate-300">
                          LaTeX TikZ Source
                        </span>
                        {isEdited ? (
                          <span className="badge-edited">● Edited</span>
                        ) : (
                          <span className="badge-original">Original</span>
                        )}
                        {compileSuccessMsg && (
                          <span className="text-[10px] font-mono text-emerald-500 font-medium animate-fadeIn">
                            ✓ {compileSuccessMsg}
                          </span>
                        )}
                      </div>

                      {/* Toolbar Buttons: Font Size, Wrap, Reset & Run */}
                      <div className="flex flex-wrap items-center gap-1.5">
                        <div className="inline-flex items-center rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/80 text-[10.5px] font-mono">
                          <button
                            type="button"
                            onClick={() => setEditorFontSize((s) => Math.max(10, s - 1))}
                            className="px-1.5 py-0.5 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300"
                            title="Decrease editor font size"
                          >
                            A-
                          </button>
                          <span className="px-1.5 text-slate-500 dark:text-slate-400 border-x border-slate-200 dark:border-slate-700">
                            {editorFontSize}
                          </span>
                          <button
                            type="button"
                            onClick={() => setEditorFontSize((s) => Math.min(18, s + 1))}
                            className="px-1.5 py-0.5 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300"
                            title="Increase editor font size"
                          >
                            A+
                          </button>
                        </div>

                        <button
                          type="button"
                          onClick={() => setEditorWordWrap((w) => !w)}
                          className={`px-2 py-1 rounded text-[10.5px] font-mono border transition-colors ${
                            editorWordWrap
                              ? 'bg-indigo-600 text-white border-indigo-600'
                              : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-200 dark:hover:bg-slate-700'
                          }`}
                          title="Toggle line wrapping"
                        >
                          Wrap
                        </button>

                        <button
                          type="button"
                          onClick={handleResetToGenerated}
                          disabled={!isEdited || isRecompiling}
                          className="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[11px] font-medium border border-slate-200 dark:border-slate-700 disabled:opacity-40 disabled:cursor-not-allowed transition-all inline-flex items-center gap-1"
                          title="Restore original generated.tex from pipeline"
                        >
                          <RotateCcw className="w-3 h-3 text-slate-400" />
                          <span>Reset</span>
                        </button>

                        <button
                          type="button"
                          onClick={handleRecompile}
                          disabled={isRecompiling}
                          className="btn-run"
                          title="Recompile LaTeX code (Ctrl+Enter)"
                        >
                          {isRecompiling ? (
                            <>
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                              <span>Compiling...</span>
                            </>
                          ) : (
                            <>
                              <Play className="w-3.5 h-3.5 fill-current" />
                              <span>Run</span>
                              <span className="text-[10px] opacity-75 font-normal ml-0.5 hidden sm:inline">(Ctrl+Enter)</span>
                            </>
                          )}
                        </button>
                      </div>
                    </div>

                    {/* Monaco Editor Canvas */}
                    <div className="monaco-body flex-1">
                      <Editor
                        height="100%"
                        language="latex"
                        theme={isDarkMode ? 'vs-dark' : 'light'}
                        value={code}
                        onChange={(val) => {
                          setCode(val || '');
                          if (compileError) {
                            setCompileError(null);
                            clearDecorations();
                          }
                        }}
                        beforeMount={handleEditorWillMount}
                        onMount={handleEditorDidMount}
                        options={{
                          minimap: { enabled: false },
                          lineNumbers: 'on',
                          fontSize: editorFontSize,
                          lineHeight: Math.round(editorFontSize * 1.55),
                          fontFamily: "'Cascadia Code', 'Fira Code', Consolas, 'Courier New', monospace",
                          fontLigatures: true,
                          automaticLayout: true,
                          tabSize: 2,
                          wordWrap: editorWordWrap ? 'on' : 'off',
                          scrollBeyondLastLine: false,
                          glyphMargin: true,
                          folding: true,
                          renderLineHighlight: 'all',
                        }}
                      />
                    </div>

                    {/* Dedicated Error Diagnostic Panel */}
                    {compileError && (
                      <div className="monaco-error-panel animate-fadeIn">
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-start gap-2 text-rose-600 dark:text-rose-400">
                            <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                            <div>
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="font-semibold text-xs text-rose-700 dark:text-rose-300">
                                  Compilation Error
                                </span>
                                {compileError.line && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      if (editorRef.current) {
                                        editorRef.current.revealLineInCenter(compileError.line);
                                        editorRef.current.setPosition({ lineNumber: compileError.line, column: 1 });
                                        editorRef.current.focus();
                                      }
                                    }}
                                    className="px-1.5 py-0.5 rounded bg-rose-200/60 dark:bg-rose-900/60 text-rose-900 dark:text-rose-200 text-[10px] font-bold border border-rose-300 dark:border-rose-800 hover:bg-rose-300/60 transition-colors"
                                    title="Click to jump to error line in editor"
                                  >
                                    Line {compileError.line}
                                  </button>
                                )}
                              </div>
                              <p className="text-xs text-rose-800 dark:text-rose-200 mt-0.5 leading-snug">
                                {compileError.message}
                              </p>
                            </div>
                          </div>

                          <div className="flex items-center gap-1.5 flex-shrink-0">
                            <button
                              type="button"
                              onClick={() => setShowFullEditorError(!showFullEditorError)}
                              className="inline-flex items-center gap-1 text-[11px] text-rose-700 dark:text-rose-400 hover:underline cursor-pointer"
                            >
                              {showFullEditorError ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                              <span>{showFullEditorError ? 'Hide Log' : 'Diagnostic Log'}</span>
                            </button>
                          </div>
                        </div>

                        {showFullEditorError && compileError.log && (
                          <pre className="mt-2.5 p-2 rounded bg-slate-950 border border-rose-900/50 text-[10.5px] font-mono text-rose-200 max-h-36 overflow-auto leading-relaxed">
                            {compileError.log}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Draggable Inner Split Divider (TikZ Code <-> Live Preview) */}
                  {activeTab === 'split' && (
                    <div
                      role="separator"
                      aria-orientation="vertical"
                      title="Drag left or right to resize editor and preview"
                      onMouseDown={(e) => {
                        e.preventDefault();
                        const container = innerSplitRef.current;
                        if (!container) return;
                        const rect = container.getBoundingClientRect();
                        const onMove = (ev) => {
                          const pct = ((ev.clientX - rect.left) / Math.max(1, rect.width)) * 100;
                          setInnerSplitPct(Math.min(75, Math.max(30, Math.round(pct))));
                        };
                        const onUp = () => {
                          window.removeEventListener('mousemove', onMove);
                          window.removeEventListener('mouseup', onUp);
                        };
                        window.addEventListener('mousemove', onMove);
                        window.addEventListener('mouseup', onUp);
                      }}
                      className="hidden xl:flex w-2.5 flex-shrink-0 cursor-col-resize items-center justify-center group select-none"
                    >
                      <div className="w-0.5 h-10 rounded-full bg-zinc-300 dark:bg-zinc-700 group-hover:bg-indigo-500 transition-colors" />
                    </div>
                  )}

                  {/* Split View Live Render Preview (Keeps last successful render visible) */}
                  {activeTab === 'split' && (
                    <div className="flex-1 min-w-0 rounded-lg border border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/40 flex flex-col overflow-hidden min-h-[380px]">
                      <div className="px-3 py-2 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 flex items-center justify-between">
                        <span className="text-[11px] font-mono font-semibold text-slate-600 dark:text-slate-400 flex items-center gap-1.5">
                          <Layers className="w-3.5 h-3.5 text-indigo-500" />
                          Live Render Preview
                        </span>
                        <div className="flex items-center gap-1.5">
                          {isRecompiling && (
                            <span className="text-[10px] font-mono text-sky-500 flex items-center gap-1">
                              <Loader2 className="w-3 h-3 animate-spin" />
                              rendering...
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => setActiveTab('svg')}
                            className="text-[11px] font-mono text-indigo-500 hover:underline"
                            title="Expand preview to full card"
                          >
                            Full View →
                          </button>
                        </div>
                      </div>

                      <div className="flex-1 p-3 flex items-center justify-center overflow-auto bg-white dark:bg-slate-950/40">
                        {svgContent ? (
                          <div
                            className="rendered-svg-target max-h-[420px]"
                            dangerouslySetInnerHTML={{ __html: svgContent }}
                          />
                        ) : svgUrl ? (
                          <img src={svgUrl} alt="Rendered OpenTikZ SVG" className="preview-img max-h-[420px]" />
                        ) : (
                          <div className="text-center text-slate-400 text-xs font-mono p-4">
                            Click <strong>Run</strong> to compile and preview.
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </BlurFade>
  );
}

export default ResultView;

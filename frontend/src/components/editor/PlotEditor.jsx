import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Play,
  Code,
  Plus,
  Trash2,
  Check,
  Copy,
  Download,
  ArrowLeft,
  Loader2,
  AlertCircle,
  GitBranch,
  LineChart,
  HelpCircle,
} from 'lucide-react';
import { downloadSvgAsPng } from '../ResultView';

function curveToExpr(c) {
  if (c?.expression) return c.expression;
  const coef = c?.coefficients || {};
  if (c?.type === 'linear') {
    const a = coef.a ?? 1;
    const b = coef.b ?? 0;
    return `${a}*x + (${b})`;
  }
  if (c?.type === 'quadratic') {
    const a = coef.a ?? 1;
    const b = coef.b ?? 0;
    const k = coef.c ?? 0;
    return `${a}*x^2 + (${b})*x + (${k})`;
  }
  return '';
}

export function PlotEditor({
  jobId,
  initialSpec,
  initialPreviewSvg = '',
  onBack,
  onSwitchToDiagram,
}) {
  const [spec, setSpec] = useState(initialSpec);
  const [saveState, setSaveState] = useState('saved'); // 'saved' | 'saving' | 'error'
  const [saveError, setSaveError] = useState(null);
  const [previewSvg, setPreviewSvg] = useState(initialPreviewSvg);
  const [compiling, setCompiling] = useState(false);
  const [compileErr, setCompileErr] = useState(null);
  const [tikzModal, setTikzModal] = useState(null);
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(null);
  const [exportOpen, setExportOpen] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [resolvedJobId, setResolvedJobId] = useState(jobId);
  const didAutoPreviewRef = useRef(false);

  useEffect(() => {
    setSpec(initialSpec);
  }, [initialSpec]);

  useEffect(() => {
    if (initialPreviewSvg) setPreviewSvg(initialPreviewSvg);
  }, [initialPreviewSvg]);

  const ensureJobId = useCallback(async () => {
    if (resolvedJobId && resolvedJobId !== 'scratch') return resolvedJobId;
    const res = await fetch('/jobs/scratch', { method: 'POST' });
    if (!res.ok) throw new Error(`Backend unavailable (HTTP ${res.status})`);
    const data = await res.json();
    setResolvedJobId(data.job_id);
    window.history.replaceState({}, '', `/editor/${encodeURIComponent(data.job_id)}`);
    return data.job_id;
  }, [resolvedJobId]);

  const persistSpec = useCallback(
    async (nextSpec) => {
      setSpec(nextSpec);
      setSaveState('saving');
      setSaveError(null);
      try {
        const targetId = await ensureJobId();
        const res = await fetch(`/jobs/${targetId}/diagram`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(nextSpec),
        });
        if (!res.ok) {
          const d = await res.json().catch(() => ({}));
          throw new Error(d.detail || `Save failed (HTTP ${res.status})`);
        }
        setSaveState('saved');
        return targetId;
      } catch (e) {
        setSaveState('error');
        setSaveError(e.message);
        return null;
      }
    },
    [ensureJobId]
  );

  const handlePreviewCompile = useCallback(async () => {
    setCompiling(true);
    setCompileErr(null);
    try {
      const targetId = await persistSpec(spec);
      if (!targetId) {
        setCompiling(false);
        return;
      }
      const res = await fetch(`/jobs/${targetId}/tikz?compile=true`, { method: 'POST' });
      const data = await res.json();
      if (data.svg_content) setPreviewSvg(data.svg_content);
      if (!data.compiled && data.error) {
        setCompileErr({ error: data.error, line: data.line });
      }
    } catch (e) {
      setCompileErr({ error: e.message, line: null });
    } finally {
      setCompiling(false);
    }
  }, [persistSpec, spec]);

  useEffect(() => {
    if (!didAutoPreviewRef.current && !initialPreviewSvg) {
      didAutoPreviewRef.current = true;
      handlePreviewCompile();
    }
  }, [initialPreviewSvg, handlePreviewCompile]);

  const handleGetTikz = async () => {
    const targetId = await persistSpec(spec);
    if (!targetId) return;
    const res = await fetch(`/jobs/${targetId}/tikz?compile=false`, { method: 'POST' });
    const data = await res.json();
    setTikzModal(data.tex_content || '');
  };

  const handleExport = async (fileType) => {
    if (downloading) return;
    setExportOpen(false);
    setDownloading(fileType);
    try {
      const targetId = await persistSpec(spec);
      if (!targetId) throw new Error('Could not save plot specification');

      const needCompile = fileType !== 'tex';
      const tikzRes = await fetch(`/jobs/${targetId}/tikz?compile=${needCompile ? 'true' : 'false'}`, {
        method: 'POST',
      });
      const tikzData = await tikzRes.json();
      if (tikzData.svg_content) setPreviewSvg(tikzData.svg_content);

      const safeFilename = `${targetId}.${fileType}`;
      if (fileType === 'tex') {
        const blob = new Blob([tikzData.tex_content || ''], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        return;
      }

      try {
        const dlRes = await fetch(`/jobs/${targetId}/download/${fileType}`);
        if (dlRes.ok) {
          const blob = await dlRes.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = safeFilename;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(url);
          return;
        }
      } catch {
        // Fallback below
      }

      const svgSrc = tikzData.svg_content || previewSvg;
      if (fileType === 'png' && svgSrc) {
        await downloadSvgAsPng(svgSrc, null, safeFilename);
        return;
      }
      if (fileType === 'svg' && svgSrc) {
        const blob = new Blob([svgSrc], { type: 'image/svg+xml;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = safeFilename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        return;
      }

      throw new Error(tikzData.error || `Unable to export .${fileType}`);
    } catch (e) {
      setSaveError(e.message);
    } finally {
      setDownloading(null);
    }
  };

  const updateCurve = (idx, patch) => {
    const nextCurves = (spec.curves || []).map((c, i) => (i === idx ? { ...c, ...patch } : c));
    persistSpec({ ...spec, curves: nextCurves });
  };

  const updatePoint = (idx, patch) => {
    const nextPts = (spec.marked_points || []).map((p, i) => (i === idx ? { ...p, ...patch } : p));
    persistSpec({ ...spec, marked_points: nextPts });
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-5 flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Results
          </button>

          {onSwitchToDiagram && (
            <div className="inline-flex items-center p-0.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 border border-zinc-200 dark:border-white/10">
              <button
                type="button"
                onClick={onSwitchToDiagram}
                className="px-2.5 py-1 rounded-md text-xs font-medium text-zinc-600 dark:text-zinc-300 hover:text-zinc-950 dark:hover:text-white inline-flex items-center gap-1"
              >
                <GitBranch className="w-3.5 h-3.5" />
                Diagram
              </button>
              <span className="px-2.5 py-1 rounded-md bg-white dark:bg-zinc-900 text-zinc-900 dark:text-white text-xs font-medium shadow-2xs inline-flex items-center gap-1">
                <LineChart className="w-3.5 h-3.5 text-indigo-500" />
                Function Plot
              </span>
            </div>
          )}

          <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100 inline-flex items-center gap-1.5">
            Plot Spec Editor
            <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 border border-indigo-500/30">
              Beta
            </span>
          </span>
          <span className="text-[11px] font-mono text-zinc-500">
            {saveState === 'saving' ? 'Saving...' : saveState === 'error' ? 'Save failed' : 'Saved'}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowHelp((h) => !h)}
            className={`px-2.5 py-1.5 rounded-lg border text-xs font-medium inline-flex items-center gap-1 ${
              showHelp
                ? 'bg-indigo-500/15 border-indigo-500/40 text-indigo-600 dark:text-indigo-300'
                : 'border-zinc-200 dark:border-white/10 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
            }`}
            title="How to use Plot Spec Editor"
          >
            <HelpCircle className="w-3.5 h-3.5" />
            Guide
          </button>
          <button
            type="button"
            onClick={handlePreviewCompile}
            disabled={compiling}
            className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
          >
            {compiling ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            Preview Compile
          </button>
          <button
            type="button"
            onClick={handleGetTikz}
            className="px-3 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5"
          >
            <Code className="w-3.5 h-3.5" />
            Get TikZ Code
          </button>

          <div className="relative">
            <button
              type="button"
              onClick={() => setExportOpen((o) => !o)}
              disabled={Boolean(downloading)}
              className="px-3 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 hover:bg-zinc-100 dark:hover:bg-zinc-800 text-xs font-medium inline-flex items-center gap-1.5"
            >
              {downloading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
              <span>{downloading ? `Exporting .${downloading}...` : 'Download'}</span>
            </button>
            {exportOpen && (
              <div
                className="absolute right-0 mt-1.5 w-44 rounded-lg border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 shadow-lg py-1 z-50"
                onMouseLeave={() => setExportOpen(false)}
              >
                {[
                  { type: 'svg', label: 'Vector SVG (.svg)' },
                  { type: 'png', label: 'High-Res Image (.png)' },
                  { type: 'pdf', label: 'Standalone PDF (.pdf)' },
                  { type: 'tex', label: 'TikZ Source (.tex)' },
                ].map((opt) => (
                  <button
                    key={opt.type}
                    type="button"
                    onClick={() => handleExport(opt.type)}
                    className="w-full text-left px-3 py-1.5 text-xs text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-between"
                  >
                    <span>{opt.label}</span>
                    <Download className="w-3 h-3 opacity-60" />
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {saveError && (
        <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">
          {saveError}
        </div>
      )}

      {showHelp && (
        <div className="p-3 rounded-xl border border-indigo-500/25 bg-indigo-500/5 text-xs text-zinc-700 dark:text-zinc-300 space-y-1">
          <p>
            <strong>Expressions:</strong> Use <code className="font-mono">x</code> as the variable — e.g. <code className="font-mono">x^2</code>, <code className="font-mono">sin(x)</code>, <code className="font-mono">cos(x)</code>, <code className="font-mono">x*ln(x)</code>, <code className="font-mono">exp(-x)</code>, <code className="font-mono">sqrt(x)</code>.
          </p>
          <p>
            <strong>Labels &amp; Preview:</strong> Wrap math in <code className="font-mono">$...$</code> for LaTeX formatting (e.g. <code className="font-mono">$x \ln(x)$</code>), then click <strong>Preview Compile</strong> to update the live SVG.
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">Title</label>
              <input
                value={spec.title || ''}
                onChange={(e) => persistSpec({ ...spec, title: e.target.value })}
                placeholder="Optional plot title"
                className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">Axis Style</label>
              <select
                value={spec.axis_lines || 'middle'}
                onChange={(e) => persistSpec({ ...spec, axis_lines: e.target.value })}
                className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs"
              >
                <option value="middle">middle</option>
                <option value="box">box</option>
                <option value="left">left</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">X Axis Label</label>
              <input
                value={spec.axis_labels?.x ?? 'x'}
                onChange={(e) =>
                  persistSpec({
                    ...spec,
                    axis_labels: { ...(spec.axis_labels || { y: 'y' }), x: e.target.value },
                  })
                }
                className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">Y Axis Label</label>
              <input
                value={spec.axis_labels?.y ?? 'y'}
                onChange={(e) =>
                  persistSpec({
                    ...spec,
                    axis_labels: { ...(spec.axis_labels || { x: 'x' }), y: e.target.value },
                  })
                }
                className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-4 gap-2">
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">X Min</label>
              <input
                type="number"
                step="0.5"
                value={spec.x_range?.[0] ?? -5}
                onChange={(e) => persistSpec({ ...spec, x_range: [Number(e.target.value), spec.x_range?.[1] ?? 5] })}
                className="w-full px-2 py-1 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">X Max</label>
              <input
                type="number"
                step="0.5"
                value={spec.x_range?.[1] ?? 5}
                onChange={(e) => persistSpec({ ...spec, x_range: [spec.x_range?.[0] ?? -5, Number(e.target.value)] })}
                className="w-full px-2 py-1 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">Y Min</label>
              <input
                type="number"
                step="0.5"
                value={spec.y_range?.[0] ?? -5}
                onChange={(e) => persistSpec({ ...spec, y_range: [Number(e.target.value), spec.y_range?.[1] ?? 5] })}
                className="w-full px-2 py-1 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-zinc-500 mb-1">Y Max</label>
              <input
                type="number"
                step="0.5"
                value={spec.y_range?.[1] ?? 5}
                onChange={(e) => persistSpec({ ...spec, y_range: [spec.y_range?.[0] ?? -5, Number(e.target.value)] })}
                className="w-full px-2 py-1 rounded-md border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
              />
            </div>
          </div>

          <div className="flex items-center gap-6 text-xs">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(spec.grid)}
                onChange={(e) => persistSpec({ ...spec, grid: e.target.checked })}
              />
              <span>Show Grid</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={spec.legend !== false}
                onChange={(e) => persistSpec({ ...spec, legend: e.target.checked })}
              />
              <span>Show Legend</span>
            </label>
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold">Curves</span>
              <button
                type="button"
                onClick={() =>
                  persistSpec({
                    ...spec,
                    curves: [
                      ...(spec.curves || []),
                      { type: 'expression', expression: 'x', label: '$y = x$', color: 'blue', style: 'solid' },
                    ],
                  })
                }
                className="text-xs text-indigo-500 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="w-3 h-3" /> Add Curve
              </button>
            </div>
            <div className="grid grid-cols-12 gap-1.5 text-[10px] font-mono text-zinc-400 px-0.5 mb-1">
              <span className="col-span-4">Expression f(x)</span>
              <span className="col-span-3">Legend Label</span>
              <span className="col-span-2">Color</span>
              <span className="col-span-2">Style</span>
              <span className="col-span-1" />
            </div>
            <div className="space-y-2">
              {(spec.curves || []).map((c, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-1.5 items-center">
                  <input
                    value={curveToExpr(c)}
                    onChange={(e) => updateCurve(idx, { type: 'expression', expression: e.target.value, coefficients: {} })}
                    placeholder="sin(x)"
                    className="col-span-4 px-2 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
                  />
                  <input
                    value={c.label || ''}
                    onChange={(e) => updateCurve(idx, { label: e.target.value })}
                    placeholder="Label"
                    className="col-span-3 px-2 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs"
                  />
                  <select
                    value={c.color || 'blue'}
                    onChange={(e) => updateCurve(idx, { color: e.target.value })}
                    className="col-span-2 px-1.5 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-[11px]"
                  >
                    <option value="blue">blue</option>
                    <option value="red">red</option>
                    <option value="green">green</option>
                    <option value="orange">orange</option>
                    <option value="purple">purple</option>
                  </select>
                  <select
                    value={c.style || 'solid'}
                    onChange={(e) => updateCurve(idx, { style: e.target.value })}
                    className="col-span-2 px-1.5 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-[11px]"
                  >
                    <option value="solid">solid</option>
                    <option value="dashed">dashed</option>
                    <option value="dotted">dotted</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => persistSpec({ ...spec, curves: spec.curves.filter((_, i) => i !== idx) })}
                    className="col-span-1 p-1 text-rose-500 hover:bg-rose-500/10 rounded flex justify-center"
                    title="Remove curve"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold">Marked Points</span>
              <button
                type="button"
                onClick={() =>
                  persistSpec({
                    ...spec,
                    marked_points: [...(spec.marked_points || []), { x: 0, y: 0, label: '(0,0)' }],
                  })
                }
                className="text-xs text-indigo-500 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="w-3 h-3" /> Add Point
              </button>
            </div>
            {(spec.marked_points || []).length > 0 && (
              <div className="grid grid-cols-12 gap-2 text-[10px] font-mono text-zinc-400 px-0.5 mb-1">
                <span className="col-span-3">X</span>
                <span className="col-span-3">Y</span>
                <span className="col-span-4">Point Label</span>
                <span className="col-span-2" />
              </div>
            )}
            <div className="space-y-2">
              {(spec.marked_points || []).map((pt, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                  <input
                    type="number"
                    step="0.1"
                    value={pt.x}
                    onChange={(e) => updatePoint(idx, { x: Number(e.target.value) })}
                    className="col-span-3 px-2 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
                  />
                  <input
                    type="number"
                    step="0.1"
                    value={pt.y}
                    onChange={(e) => updatePoint(idx, { y: Number(e.target.value) })}
                    className="col-span-3 px-2 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs font-mono"
                  />
                  <input
                    value={pt.label || ''}
                    onChange={(e) => updatePoint(idx, { label: e.target.value })}
                    className="col-span-4 px-2 py-1 rounded border border-zinc-200 dark:border-white/10 bg-zinc-50 dark:bg-zinc-950 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      persistSpec({ ...spec, marked_points: spec.marked_points.filter((_, i) => i !== idx) })
                    }
                    className="col-span-2 p-1 text-rose-500 hover:bg-rose-500/10 rounded flex justify-center"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 flex flex-col">
          <div className="flex items-center justify-between mb-2">
            <h4 className="text-xs font-semibold">Live Preview</h4>
            {compiling && <span className="text-[11px] font-mono text-indigo-500">Compiling...</span>}
          </div>
          {compileErr && (
            <div className="mb-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{compileErr.error} {compileErr.line ? `(line ${compileErr.line})` : ''}</span>
            </div>
          )}
          <div className="flex-1 min-h-[360px] rounded-lg border border-zinc-200 dark:border-white/10 bg-white flex items-center justify-center p-2 overflow-auto">
            {previewSvg ? (
              <div className="w-full flex justify-center [&>svg]:max-w-full [&>svg]:h-auto" dangerouslySetInnerHTML={{ __html: previewSvg }} />
            ) : (
              <span className="text-xs text-zinc-400 font-mono">
                {compiling ? 'Rendering plot...' : 'Click Preview Compile to render plot'}
              </span>
            )}
          </div>
        </div>
      </div>

      {tikzModal !== null && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4" onClick={() => setTikzModal(null)}>
          <div className="w-full max-w-2xl rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 p-4 space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-semibold">Generated TikZ / pgfplots Code</h4>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(tikzModal);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 1800);
                  }}
                  className="px-2.5 py-1 rounded-md border border-zinc-200 dark:border-white/10 text-xs inline-flex items-center gap-1"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const blob = new Blob([tikzModal], { type: 'text/plain;charset=utf-8' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `${resolvedJobId}.tex`;
                    a.click();
                    URL.revokeObjectURL(url);
                  }}
                  className="px-2.5 py-1 rounded-md bg-indigo-600 text-white text-xs inline-flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> .tex
                </button>
              </div>
            </div>
            <pre className="max-h-96 overflow-auto p-3 rounded-lg bg-zinc-950 text-zinc-100 text-xs font-mono">{tikzModal}</pre>
          </div>
        </div>
      )}
    </div>
  );
}

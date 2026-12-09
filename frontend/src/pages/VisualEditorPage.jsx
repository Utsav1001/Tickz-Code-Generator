import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  addEdge,
  useNodesState,
  useEdgesState,
  ReactFlowProvider,
  BaseEdge,
  EdgeLabelRenderer,
  getSmoothStepPath,
  getStraightPath,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  ArrowLeft,
  Undo2,
  Redo2,
  Grid,
  Save,
  RotateCcw,
  Sparkles,
  Play,
  Code,
  Trash2,
  Copy,
  Check,
  Download,
  Loader2,
  AlertCircle,
  X,
  GitBranch,
  LineChart,
  HelpCircle,
} from 'lucide-react';
import { DiagramNode } from '../components/editor/DiagramNode';
import { PlotEditor } from '../components/editor/PlotEditor';
import { downloadSvgAsPng } from '../components/ResultView';
import {
  diagramToReactFlow,
  reactFlowToDiagram,
  PX_PER_CM,
  GRID_SNAP_PX,
} from '../lib/diagramFlowConverter';

const NODE_TYPES = { diagramNode: DiagramNode };

function AlignedSmoothStepEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  style,
  markerEnd,
  markerStart,
  label,
}) {
  const isNearVertical = Math.abs(sourceX - targetX) <= 10;
  const isNearHorizontal = Math.abs(sourceY - targetY) <= 10;

  let edgePath;
  let labelX;
  let labelY;

  if (isNearVertical) {
    [edgePath, labelX, labelY] = getStraightPath({
      sourceX,
      sourceY,
      targetX: sourceX,
      targetY,
    });
  } else if (isNearHorizontal) {
    [edgePath, labelX, labelY] = getStraightPath({
      sourceX,
      sourceY,
      targetX,
      targetY: sourceY,
    });
  } else {
    [edgePath, labelX, labelY] = getSmoothStepPath({
      sourceX,
      sourceY,
      sourcePosition,
      targetX,
      targetY,
      targetPosition,
      borderRadius: 8,
    });
  }

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        markerEnd={markerEnd}
        markerStart={markerStart}
        style={style}
        interactionWidth={20}
      />
      {label ? (
        <EdgeLabelRenderer>
          <div
            style={{
              position: 'absolute',
              transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
              pointerEvents: 'all',
            }}
            className="px-1.5 py-0.5 rounded bg-white/95 dark:bg-zinc-900/95 border border-zinc-200 dark:border-zinc-700 text-[11px] font-medium text-zinc-800 dark:text-zinc-200 shadow-2xs"
          >
            {label}
          </div>
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}

const EDGE_TYPES = { smoothstep: AlignedSmoothStepEdge };

const PALETTE_ITEMS = [
  {
    type: 'terminal',
    label: 'Terminal',
    defaultText: 'START',
    symbol: (
      <svg viewBox="0 0 48 28" className="w-9 h-6">
        <rect x="3" y="4" width="42" height="20" rx="10" className="fill-emerald-50 dark:fill-emerald-950/70 stroke-emerald-600 dark:stroke-emerald-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'process',
    label: 'Process',
    defaultText: 'Process',
    symbol: (
      <svg viewBox="0 0 48 28" className="w-9 h-6">
        <rect x="3" y="4" width="42" height="20" rx="3" className="fill-sky-50 dark:fill-sky-950/70 stroke-sky-600 dark:stroke-sky-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'decision',
    label: 'Decision',
    defaultText: 'Condition?',
    symbol: (
      <svg viewBox="0 0 48 32" className="w-9 h-6">
        <polygon points="24,2 45,16 24,30 3,16" className="fill-amber-50 dark:fill-amber-950/70 stroke-amber-500 dark:stroke-amber-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'io',
    label: 'I/O',
    defaultText: 'Input / Output',
    symbol: (
      <svg viewBox="0 0 48 28" className="w-9 h-6">
        <polygon points="10,4 45,4 38,24 3,24" className="fill-sky-50 dark:fill-sky-950/70 stroke-sky-600 dark:stroke-sky-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'circle',
    label: 'Circle',
    defaultText: '',
    symbol: (
      <svg viewBox="0 0 32 32" className="w-7 h-7">
        <circle cx="16" cy="16" r="11" className="fill-emerald-50 dark:fill-emerald-950/70 stroke-emerald-600 dark:stroke-emerald-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'block',
    label: 'Block',
    defaultText: 'Block',
    symbol: (
      <svg viewBox="0 0 48 28" className="w-9 h-6">
        <rect x="3" y="4" width="42" height="20" rx="3" className="fill-zinc-100 dark:fill-zinc-800 stroke-zinc-500 dark:stroke-zinc-400" strokeWidth="2.2" />
      </svg>
    ),
  },
  {
    type: 'operator',
    label: 'Operator',
    defaultText: '+',
    symbol: (
      <svg viewBox="0 0 32 32" className="w-7 h-7">
        <rect x="5" y="5" width="22" height="22" rx="4" className="fill-zinc-100 dark:fill-zinc-800 stroke-zinc-500 dark:stroke-zinc-400" strokeWidth="2" />
        <path d="M16 11v10M11 16h10" className="stroke-zinc-700 dark:stroke-zinc-200" strokeWidth="2" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    type: 'text',
    label: 'Text',
    defaultText: 'Label',
    symbol: (
      <span className="text-sm font-serif font-semibold text-zinc-700 dark:text-zinc-200">T</span>
    ),
  },
];

function EditorCanvasInner({ jobId, theme = 'dark', onBack }) {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [diagramType, setDiagramType] = useState('flowchart');
  const [plotSpec, setPlotSpec] = useState(null);
  const [hasManualCodeEdits, setHasManualCodeEdits] = useState(false);

  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [snapToGrid, setSnapToGrid] = useState(true);
  const [isLocked, setIsLocked] = useState(false);
  const [saveStatus, setSaveStatus] = useState('saved'); // 'saved' | 'saving' | 'error'
  const [saveError, setSaveError] = useState(null);

  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState(null);

  const [previewPanel, setPreviewPanel] = useState(false);
  const [previewSvg, setPreviewSvg] = useState('');
  const [compiling, setCompiling] = useState(false);
  const [compileErr, setCompileErr] = useState(null);
  const [tikzModal, setTikzModal] = useState(null);
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(null);
  const [exportOpen, setExportOpen] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [resolvedJobId, setResolvedJobId] = useState(jobId);

  useEffect(() => {
    setResolvedJobId(jobId);
  }, [jobId]);

  const ensureBackendJobId = useCallback(async () => {
    if (resolvedJobId && resolvedJobId !== 'scratch') return resolvedJobId;
    const res = await fetch('/jobs/scratch', { method: 'POST' });
    if (!res.ok) throw new Error(`Backend unavailable (HTTP ${res.status})`);
    const data = await res.json();
    setResolvedJobId(data.job_id);
    window.history.replaceState({}, '', `/editor/${encodeURIComponent(data.job_id)}`);
    return data.job_id;
  }, [resolvedJobId]);

  const historyRef = useRef([]);
  const historyIdxRef = useRef(-1);
  const clipboardRef = useRef(null);
  const autosaveTimerRef = useRef(null);
  const isHydratingRef = useRef(false);

  const handleLabelChange = useCallback(
    (nodeId, newLabel) => {
      setNodes((nds) =>
        nds.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, label: newLabel } } : n))
      );
    },
    [setNodes]
  );

  const attachCallbacks = useCallback(
    (rfNodes) =>
      rfNodes.map((n) => ({
        ...n,
        data: { ...n.data, onLabelChange: handleLabelChange },
      })),
    [handleLabelChange]
  );

  const pushHistory = useCallback((rfNodes, rfEdges) => {
    const snap = JSON.stringify({
      nodes: rfNodes.map((n) => ({ ...n, data: { ...n.data, onLabelChange: undefined } })),
      edges: rfEdges,
    });
    const slice = historyRef.current.slice(0, historyIdxRef.current + 1);
    if (slice[slice.length - 1] === snap) return;
    slice.push(snap);
    if (slice.length > 40) slice.shift();
    historyRef.current = slice;
    historyIdxRef.current = slice.length - 1;
  }, []);

  const loadJobAndStructure = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      if (jobId === 'scratch') {
        const starter = {
          diagram_type: 'flowchart',
          nodes: [
            {
              id: 'n1',
              type: 'terminal',
              label: 'Start',
              approx_position: { x: 500, y: 250 },
              bbox: { x: 0.5, y: 0.25, w: 0.16, h: 0.08 },
            },
            {
              id: 'n2',
              type: 'process',
              label: 'Process Step',
              approx_position: { x: 500, y: 550 },
              bbox: { x: 0.5, y: 0.55, w: 0.2, h: 0.09 },
            },
          ],
          edges: [{ from_id: 'n1', to_id: 'n2', label: null, bidirectional: false }],
        };
        setPlotSpec(null);
        setDiagramType('flowchart');
        const { nodes: rfNodes, edges: rfEdges } = diagramToReactFlow(starter);
        isHydratingRef.current = true;
        const withCb = attachCallbacks(rfNodes);
        setNodes(withCb);
        setEdges(rfEdges);
        historyRef.current = [];
        historyIdxRef.current = -1;
        pushHistory(withCb, rfEdges);
        setTimeout(() => {
          isHydratingRef.current = false;
        }, 100);
        return;
      }

      const [jobRes, structRes] = await Promise.all([
        fetch(`/jobs/${jobId}`),
        fetch(`/jobs/${jobId}/structure`),
      ]);
      if (!structRes.ok) throw new Error(`Structure load failed (HTTP ${structRes.status})`);

      const jobData = jobRes.ok ? await jobRes.json() : null;
      const structData = await structRes.json();

      const manualEdited =
        Boolean(jobData?.tex_content && jobData?.original_tex && jobData.tex_content !== jobData.original_tex);
      setHasManualCodeEdits(manualEdited);
      if (jobData?.svg_content) setPreviewSvg(jobData.svg_content);

      if (structData?.diagram_type === 'plot') {
        setDiagramType('plot');
        setPlotSpec(structData);
      } else {
        setPlotSpec(null);
        setDiagramType(structData?.diagram_type || 'flowchart');
        const { nodes: rfNodes, edges: rfEdges } = diagramToReactFlow(structData);
        isHydratingRef.current = true;
        const withCb = attachCallbacks(rfNodes);
        setNodes(withCb);
        setEdges(rfEdges);
        historyRef.current = [];
        historyIdxRef.current = -1;
        pushHistory(withCb, rfEdges);
        setTimeout(() => {
          isHydratingRef.current = false;
        }, 100);
      }
    } catch (e) {
      setLoadError(e.message);
    } finally {
      setLoading(false);
    }
  }, [jobId, attachCallbacks, pushHistory, setNodes, setEdges]);

  useEffect(() => {
    loadJobAndStructure();
  }, [loadJobAndStructure]);

  const saveCurrentDiagram = useCallback(
    async (rfNodes = nodes, rfEdges = edges) => {
      if (hasManualCodeEdits || diagramType === 'plot') return true;
      if (jobId === 'scratch') {
        setSaveStatus('saved');
        return true;
      }
      setSaveStatus('saving');
      setSaveError(null);
      try {
        const payload = reactFlowToDiagram(rfNodes, rfEdges, diagramType);
        const res = await fetch(`/jobs/${jobId}/diagram`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `Save failed (HTTP ${res.status})`);
        }
        setSaveStatus('saved');
        return true;
      } catch (e) {
        setSaveStatus('error');
        setSaveError(e.message);
        return false;
      }
    },
    [nodes, edges, diagramType, jobId, hasManualCodeEdits]
  );

  // Debounced autosave & history snapshot when nodes/edges change
  useEffect(() => {
    if (loading || isHydratingRef.current || hasManualCodeEdits || diagramType === 'plot') return;
    pushHistory(nodes, edges);
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(() => {
      saveCurrentDiagram(nodes, edges);
    }, 1100);
    return () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, [nodes, edges, loading, hasManualCodeEdits, diagramType, pushHistory, saveCurrentDiagram]);

  const handleUndo = useCallback(() => {
    if (historyIdxRef.current <= 0) return;
    historyIdxRef.current -= 1;
    const snap = JSON.parse(historyRef.current[historyIdxRef.current]);
    isHydratingRef.current = true;
    setNodes(attachCallbacks(snap.nodes));
    setEdges(snap.edges);
    setTimeout(() => {
      isHydratingRef.current = false;
    }, 60);
  }, [attachCallbacks, setNodes, setEdges]);

  const handleRedo = useCallback(() => {
    if (historyIdxRef.current >= historyRef.current.length - 1) return;
    historyIdxRef.current += 1;
    const snap = JSON.parse(historyRef.current[historyIdxRef.current]);
    isHydratingRef.current = true;
    setNodes(attachCallbacks(snap.nodes));
    setEdges(snap.edges);
    setTimeout(() => {
      isHydratingRef.current = false;
    }, 60);
  }, [attachCallbacks, setNodes, setEdges]);

  const onConnect = useCallback(
    (params) => {
      setEdges((eds) =>
        addEdge(
          {
            ...params,
            id: `e_${Date.now()}_${params.source}_${params.target}`,
            type: 'smoothstep',
            markerEnd: { type: 'arrowclosed' },
            data: { label: null, bidirectional: false },
          },
          eds
        )
      );
    },
    [setEdges]
  );

  const addShapeNode = useCallback(
    (shapeType, defaultText, pos = null) => {
      const id = `n_${Date.now().toString(36)}`;
      const isSmall = shapeType === 'operator' || shapeType === 'circle';
      const width = isSmall ? 54 : 138;
      const height = isSmall ? 48 : 54;
      const newNode = {
        id,
        type: 'diagramNode',
        position: pos || { x: 240 + (nodes.length % 5) * 24, y: 140 + (nodes.length % 5) * 24 },
        width,
        height,
        style: { width, height },
        data: {
          label: defaultText,
          shapeType,
          sizeClass: shapeType === 'operator' ? 'small' : 'medium',
          onLabelChange: handleLabelChange,
        },
      };
      setNodes((nds) => [...nds, newNode]);
      setSelectedNodeId(id);
      setSelectedEdgeId(null);
    },
    [nodes.length, handleLabelChange, setNodes]
  );

  const deleteSelection = useCallback(() => {
    if (selectedNodeId) {
      setNodes((nds) => nds.filter((n) => n.id !== selectedNodeId));
      setEdges((eds) => eds.filter((e) => e.source !== selectedNodeId && e.target !== selectedNodeId));
      setSelectedNodeId(null);
    } else if (selectedEdgeId) {
      setEdges((eds) => eds.filter((e) => e.id !== selectedEdgeId));
      setSelectedEdgeId(null);
    }
  }, [selectedNodeId, selectedEdgeId, setNodes, setEdges]);

  // Keyboard shortcuts: Ctrl+Z, Ctrl+Shift+Z, Ctrl+C, Ctrl+V, Ctrl+S, Delete
  useEffect(() => {
    const onKeyDown = (e) => {
      const tag = document.activeElement?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) handleRedo();
        else handleUndo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        saveCurrentDiagram();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c' && selectedNodeId) {
        const found = nodes.find((n) => n.id === selectedNodeId);
        if (found) clipboardRef.current = JSON.parse(JSON.stringify({ ...found, data: { ...found.data, onLabelChange: undefined } }));
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v' && clipboardRef.current) {
        e.preventDefault();
        const src = clipboardRef.current;
        const id = `n_${Date.now().toString(36)}`;
        const copyNode = {
          ...src,
          id,
          position: { x: (src.position?.x || 100) + 30, y: (src.position?.y || 100) + 30 },
          selected: true,
          data: { ...src.data, onLabelChange: handleLabelChange },
        };
        setNodes((nds) => [...nds.map((n) => ({ ...n, selected: false })), copyNode]);
        setSelectedNodeId(id);
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        deleteSelection();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleUndo, handleRedo, saveCurrentDiagram, selectedNodeId, nodes, handleLabelChange, setNodes, deleteSelection]);

  const handleResetOriginal = async () => {
    const res = await fetch(`/jobs/${jobId}/diagram/reset`, { method: 'POST' });
    if (res.ok) {
      const data = await res.json();
      const { nodes: rfN, edges: rfE } = diagramToReactFlow(data.structure);
      isHydratingRef.current = true;
      setNodes(attachCallbacks(rfN));
      setEdges(rfE);
      setHasManualCodeEdits(false);
      setSaveStatus('saved');
      setTimeout(() => {
        isHydratingRef.current = false;
      }, 80);
    }
  };

  const handleDiscardCodeEdits = async () => {
    const res = await fetch(`/jobs/${jobId}/edited-tex`, { method: 'DELETE' });
    if (res.ok) {
      setHasManualCodeEdits(false);
      loadJobAndStructure();
    }
  };

  const handleAutoLayout = async () => {
    await saveCurrentDiagram();
    const res = await fetch(`/jobs/${jobId}/autolayout`, { method: 'POST' });
    if (res.ok) {
      const data = await res.json();
      const { nodes: rfN, edges: rfE } = diagramToReactFlow(data.structure);
      isHydratingRef.current = true;
      setNodes(attachCallbacks(rfN));
      setEdges(rfE);
      setTimeout(() => {
        isHydratingRef.current = false;
      }, 80);
    }
  };

  const handlePreviewCompile = async () => {
    setPreviewPanel(true);
    setCompiling(true);
    setCompileErr(null);
    try {
      const targetId = await ensureBackendJobId();
      const payload = reactFlowToDiagram(nodes, edges, diagramType);
      const saveRes = await fetch(`/jobs/${targetId}/diagram`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!saveRes.ok) {
        const err = await saveRes.json().catch(() => ({}));
        throw new Error(err.detail || `Save failed (HTTP ${saveRes.status})`);
      }
      const res = await fetch(`/jobs/${targetId}/tikz?compile=true`, { method: 'POST' });
      const data = await res.json();
      if (data.svg_content) setPreviewSvg(data.svg_content);
      if (!data.compiled && data.error) {
        setCompileErr({ error: data.error, line: data.line, log: data.log });
      }
    } catch (e) {
      setCompileErr({ error: e.message, line: null, log: '' });
    } finally {
      setCompiling(false);
    }
  };

  const handleGetTikz = async () => {
    await saveCurrentDiagram();
    const targetId = await ensureBackendJobId();
    const res = await fetch(`/jobs/${targetId}/tikz?compile=false`, { method: 'POST' });
    const data = await res.json();
    setTikzModal(data.tex_content || '');
  };

  const handleExport = async (fileType) => {
    if (downloading) return;
    setExportOpen(false);
    setDownloading(fileType);
    try {
      const targetId = await ensureBackendJobId();
      const payload = reactFlowToDiagram(nodes, edges, diagramType);
      const saveRes = await fetch(`/jobs/${targetId}/diagram`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!saveRes.ok) {
        const err = await saveRes.json().catch(() => ({}));
        throw new Error(err.detail || `Save failed (HTTP ${saveRes.status})`);
      }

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

      if (fileType === 'png' && (tikzData.svg_content || previewSvg)) {
        await downloadSvgAsPng(tikzData.svg_content || previewSvg, null, safeFilename);
        return;
      }
      if (fileType === 'svg' && (tikzData.svg_content || previewSvg)) {
        const blob = new Blob([tikzData.svg_content || previewSvg], { type: 'image/svg+xml;charset=utf-8' });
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

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto p-6 space-y-4 animate-pulse">
        <div className="h-12 rounded-xl bg-zinc-200 dark:bg-zinc-800" />
        <div className="grid grid-cols-12 gap-4 h-[560px]">
          <div className="col-span-2 rounded-xl bg-zinc-200 dark:bg-zinc-800" />
          <div className="col-span-7 rounded-xl bg-zinc-200 dark:bg-zinc-800" />
          <div className="col-span-3 rounded-xl bg-zinc-200 dark:bg-zinc-800" />
        </div>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="max-w-xl mx-auto my-12 p-6 rounded-xl border border-rose-500/30 bg-rose-500/10 text-center space-y-3">
        <AlertCircle className="w-8 h-8 text-rose-500 mx-auto" />
        <h3 className="text-sm font-semibold">Failed to load editor</h3>
        <p className="text-xs font-mono text-rose-400">{loadError}</p>
        <button type="button" onClick={onBack} className="px-4 py-1.5 rounded-lg bg-zinc-900 text-white text-xs">
          Back to Results
        </button>
      </div>
    );
  }

  if (diagramType === 'plot' && plotSpec) {
    return (
      <PlotEditor
        jobId={resolvedJobId}
        initialSpec={plotSpec}
        initialPreviewSvg={previewSvg}
        onBack={onBack}
        onSwitchToDiagram={() => setDiagramType('flowchart')}
      />
    );
  }

  const selectedNode = nodes.find((n) => n.id === selectedNodeId);
  const selectedEdge = edges.find((e) => e.id === selectedEdgeId);

  const selXCm = selectedNode ? ((selectedNode.position.x + (selectedNode.width || 130) / 2) / PX_PER_CM).toFixed(1) : null;
  const selYCm = selectedNode ? ((selectedNode.position.y + (selectedNode.height || 54) / 2) / PX_PER_CM).toFixed(1) : null;
  const selWCm = selectedNode ? ((selectedNode.measured?.width || selectedNode.width || 130) / PX_PER_CM).toFixed(1) : null;
  const selHCm = selectedNode ? ((selectedNode.measured?.height || selectedNode.height || 54) / PX_PER_CM).toFixed(1) : null;

  return (
    <div className="flex flex-col h-[calc(100vh-64px)] w-full overflow-hidden">
      {/* Mobile read-only notice */}
      <div className="md:hidden p-6 text-center space-y-3">
        <p className="text-sm font-medium">Visual diagram editing is read-only on narrow mobile screens.</p>
        <p className="text-xs text-zinc-500">Open on a tablet or desktop viewport to drag, resize, and wire nodes.</p>
        <div className="rounded-xl border border-zinc-200 dark:border-white/10 bg-white p-3">
          {previewSvg ? <div dangerouslySetInnerHTML={{ __html: previewSvg }} /> : <span className="text-xs text-zinc-400">Preview unavailable</span>}
        </div>
        <button type="button" onClick={onBack} className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium">
          Back to Results
        </button>
      </div>

      {/* Desktop / Tablet Interactive Editor */}
      <div className="hidden md:flex flex-col flex-1 min-h-0">
        {/* Manual-Code-Edit Banner */}
        {hasManualCodeEdits && (
          <div className="px-4 py-2.5 bg-amber-500/15 border-b border-amber-500/30 flex items-center justify-between text-xs text-amber-900 dark:text-amber-200">
            <span>
              <strong>Visual editing disabled:</strong> TikZ source was manually edited in the Monaco editor.
            </span>
            <button
              type="button"
              onClick={handleDiscardCodeEdits}
              className="px-3 py-1 rounded-md bg-amber-600 hover:bg-amber-500 text-white font-medium text-xs"
            >
              Discard code edits
            </button>
          </div>
        )}

        {saveError && (
          <div className="px-4 py-2 bg-rose-500/15 border-b border-rose-500/30 text-xs text-rose-500 font-mono">
            Save error: {saveError}
          </div>
        )}

        {showHelp && (
          <div className="px-4 py-2 bg-indigo-500/10 border-b border-indigo-500/25 text-xs text-zinc-700 dark:text-zinc-200 flex flex-wrap items-center justify-between gap-2">
            <span>
              <strong>Diagram Guide:</strong> Click a shape symbol on the left to add &bull; Double-click a node to rename &bull; Drag purple handles to connect &bull; Click any arrow to flip, make bidirectional (<code className="font-mono">&harr;</code>), or change style &bull; <code className="font-mono">Ctrl+Z</code>/<code className="font-mono">Ctrl+Shift+Z</code>/<code className="font-mono">Delete</code>.
            </span>
            <button type="button" onClick={() => setShowHelp(false)} className="text-zinc-500 hover:text-zinc-800 dark:hover:text-white">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Top Toolbar */}
        <div className="px-3 py-2 border-b border-zinc-200 dark:border-white/[0.08] bg-white dark:bg-zinc-900 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onBack}
              className="px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Results
            </button>

            <span className="text-xs font-semibold text-zinc-900 dark:text-zinc-100 inline-flex items-center gap-1.5">
              Visual Editor
              <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 border border-indigo-500/30">
                Beta
              </span>
            </span>

            <div className="inline-flex items-center p-0.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 border border-zinc-200 dark:border-white/10">
              <span className="px-2.5 py-1 rounded-md bg-white dark:bg-zinc-900 text-zinc-900 dark:text-white text-xs font-medium shadow-2xs inline-flex items-center gap-1">
                <GitBranch className="w-3.5 h-3.5 text-indigo-500" />
                Diagram
              </span>
              <button
                type="button"
                onClick={() => {
                  if (!plotSpec) {
                    setPlotSpec({
                      diagram_type: 'plot',
                      title: '',
                      axis_labels: { x: 'x', y: 'y' },
                      x_range: [-3, 3],
                      y_range: [-2, 6],
                      grid: true,
                      curves: [
                        { type: 'expression', expression: 'x^2', label: '$y = x^2$', color: 'blue', style: 'solid' },
                        { type: 'expression', expression: 'x', label: '$y = x$', color: 'red', style: 'dashed' },
                      ],
                      marked_points: [],
                      legend: true,
                      legend_pos: 'north west',
                      axis_lines: 'middle',
                    });
                  }
                  setDiagramType('plot');
                }}
                className="px-2.5 py-1 rounded-md text-xs font-medium text-zinc-600 dark:text-zinc-300 hover:text-zinc-950 dark:hover:text-white inline-flex items-center gap-1"
              >
                <LineChart className="w-3.5 h-3.5" />
                Function Plot
              </button>
            </div>

            <div className="h-5 w-px bg-zinc-200 dark:bg-white/10" />

            <button type="button" onClick={handleUndo} title="Undo (Ctrl+Z)" className="p-1.5 rounded hover:bg-zinc-100 dark:hover:bg-zinc-800">
              <Undo2 className="w-4 h-4" />
            </button>
            <button type="button" onClick={handleRedo} title="Redo (Ctrl+Shift+Z)" className="p-1.5 rounded hover:bg-zinc-100 dark:hover:bg-zinc-800">
              <Redo2 className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => setSnapToGrid((s) => !s)}
              className={`px-2.5 py-1 rounded-md text-xs font-mono border inline-flex items-center gap-1 ${
                snapToGrid
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : 'border-zinc-200 dark:border-white/10 text-zinc-600 dark:text-zinc-300'
              }`}
            >
              <Grid className="w-3.5 h-3.5" />
              Snap 0.1cm
            </button>

            <span className="text-[11px] font-mono text-zinc-500 ml-1">
              {saveStatus === 'saving' ? 'Saving...' : saveStatus === 'error' ? 'Save failed' : 'Saved'}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => saveCurrentDiagram()}
              disabled={hasManualCodeEdits}
              className="px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5 disabled:opacity-40"
            >
              <Save className="w-3.5 h-3.5" />
              Save
            </button>
            <button
              type="button"
              onClick={handleResetOriginal}
              className="px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset to original
            </button>
            <button
              type="button"
              onClick={handleAutoLayout}
              disabled={hasManualCodeEdits}
              className="px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 text-xs font-medium hover:bg-zinc-100 dark:hover:bg-zinc-800 inline-flex items-center gap-1.5 disabled:opacity-40"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Auto-layout
            </button>
            <button
              type="button"
              onClick={handlePreviewCompile}
              disabled={compiling}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
            >
              {compiling ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              Preview compile
            </button>
            <button
              type="button"
              onClick={handleGetTikz}
              className="px-3 py-1.5 rounded-lg bg-zinc-900 dark:bg-white text-white dark:text-zinc-900 text-xs font-medium inline-flex items-center gap-1.5"
            >
              <Code className="w-3.5 h-3.5" />
              Get TikZ code
            </button>

            <button
              type="button"
              onClick={() => setShowHelp((h) => !h)}
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-medium inline-flex items-center gap-1 ${
                showHelp
                  ? 'bg-indigo-500/15 border-indigo-500/40 text-indigo-600 dark:text-indigo-300'
                  : 'border-zinc-200 dark:border-white/10 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'
              }`}
              title="How to use Visual Diagram Editor"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              Guide
            </button>

            <div className="relative">
              <button
                type="button"
                onClick={() => setExportOpen((o) => !o)}
                disabled={Boolean(downloading)}
                className="px-3 py-1.5 rounded-lg border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 hover:bg-zinc-100 dark:hover:bg-zinc-800 text-xs font-medium inline-flex items-center gap-1.5"
                title="Download rendered diagram (.tex, .pdf, .png, .svg)"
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

        {/* Main 3-Column Editor Workspace */}
        <div className="flex flex-1 min-h-0 overflow-hidden">
          {/* Left Shape Palette */}
          <aside className="w-28 border-r border-zinc-200 dark:border-white/[0.08] bg-zinc-50 dark:bg-zinc-950 p-2.5 flex flex-col gap-2 overflow-y-auto">
            <span className="text-[10px] font-mono uppercase tracking-wider text-zinc-500 text-center">Shapes</span>
            <div className="grid grid-cols-2 gap-1.5">
              {PALETTE_ITEMS.map((item) => (
                <button
                  key={item.type}
                  type="button"
                  disabled={hasManualCodeEdits || isLocked}
                  onClick={() => addShapeNode(item.type, item.defaultText)}
                  title={`Add ${item.label}`}
                  aria-label={`Add ${item.label}`}
                  className="h-11 rounded-lg border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 hover:border-indigo-500 hover:bg-indigo-50/40 dark:hover:bg-indigo-950/30 flex items-center justify-center transition-colors disabled:opacity-40 cursor-pointer"
                >
                  {item.symbol}
                </button>
              ))}
            </div>
          </aside>

          {/* Centre React Flow Canvas */}
          <div className={`flex-1 relative min-w-0 bg-slate-50 dark:bg-zinc-950 ${hasManualCodeEdits ? 'pointer-events-none opacity-60' : ''}`}>
            <ReactFlow
              nodes={nodes.map((n) => ({ ...n, data: { ...n.data, locked: isLocked } }))}
              edges={edges.map((e) => {
                const strokeColor = e.selected
                  ? '#6366f1'
                  : theme === 'dark'
                    ? '#94a3b8'
                    : '#334155';
                return {
                  ...e,
                  style: { ...e.style, stroke: strokeColor, strokeWidth: 2 },
                  markerEnd: e.markerEnd ? { ...e.markerEnd, color: strokeColor } : { type: 'arrowclosed', color: strokeColor },
                  ...(e.markerStart ? { markerStart: { ...e.markerStart, color: strokeColor } } : {}),
                };
              })}
              nodeTypes={NODE_TYPES}
              edgeTypes={EDGE_TYPES}
              colorMode={theme}
              style={{
                backgroundColor: theme === 'dark' ? '#09090b' : '#f8fafc',
                colorScheme: theme,
                '--xy-background-color': theme === 'dark' ? '#09090b' : '#f8fafc',
                '--xy-controls-button-background-color': theme === 'dark' ? '#18181b' : '#ffffff',
                '--xy-controls-button-background-color-hover': theme === 'dark' ? '#27272a' : '#f1f5f9',
                '--xy-controls-button-color': theme === 'dark' ? '#e4e4e7' : '#0f172a',
                '--xy-controls-button-border-color': theme === 'dark' ? '#27272a' : '#e2e8f0',
                '--xy-minimap-background-color': theme === 'dark' ? '#18181b' : '#ffffff',
              }}
              defaultEdgeOptions={{
                type: 'smoothstep',
                style: { stroke: theme === 'dark' ? '#94a3b8' : '#334155', strokeWidth: 2 },
                markerEnd: { type: 'arrowclosed', color: theme === 'dark' ? '#94a3b8' : '#334155' },
              }}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              nodesDraggable={!isLocked}
              nodesConnectable={!isLocked}
              elementsSelectable={!isLocked}
              snapToGrid={snapToGrid}
              snapGrid={[GRID_SNAP_PX, GRID_SNAP_PX]}
              onNodeClick={(_, n) => {
                setSelectedNodeId(n.id);
                setSelectedEdgeId(null);
              }}
              onEdgeClick={(_, e) => {
                setSelectedEdgeId(e.id);
                setSelectedNodeId(null);
              }}
              onPaneClick={() => {
                setSelectedNodeId(null);
                setSelectedEdgeId(null);
              }}
              fitView
            >
              <Background
                color={theme === 'dark' ? '#3f3f46' : '#cbd5e1'}
                gap={14}
                size={1.2}
              />
              <Controls
                onInteractiveChange={(nextInteractive) => setIsLocked(!nextInteractive)}
              />
              <MiniMap
                pannable
                zoomable
                nodeColor={theme === 'dark' ? '#6366f1' : '#334155'}
                maskColor={theme === 'dark' ? 'rgba(9, 9, 11, 0.7)' : 'rgba(241, 245, 249, 0.75)'}
              />
            </ReactFlow>
          </div>

          {/* Right Properties Panel */}
          <aside className="w-64 border-l border-zinc-200 dark:border-white/[0.08] bg-zinc-50 dark:bg-zinc-950 p-3.5 overflow-y-auto space-y-4">
            <span className="text-[11px] font-mono uppercase tracking-wider text-zinc-500 block">Properties</span>

            {selectedNode ? (
              <div className="space-y-3 text-xs">
                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Label</label>
                  <input
                    value={selectedNode.data?.label ?? ''}
                    onChange={(e) => handleLabelChange(selectedNode.id, e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Shape</label>
                  <select
                    value={selectedNode.data?.shapeType || 'process'}
                    onChange={(e) => {
                      const val = e.target.value;
                      setNodes((nds) =>
                        nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, shapeType: val } } : n))
                      );
                    }}
                    className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                  >
                    {PALETTE_ITEMS.map((it) => (
                      <option key={it.type} value={it.type}>{it.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Size Class</label>
                  <select
                    value={selectedNode.data?.sizeClass || 'medium'}
                    onChange={(e) => {
                      const val = e.target.value;
                      setNodes((nds) =>
                        nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, sizeClass: val } } : n))
                      );
                    }}
                    className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                  >
                    <option value="small">small</option>
                    <option value="medium">medium</option>
                    <option value="large">large</option>
                  </select>
                </div>
                <div className="pt-1 font-mono text-[11px] text-zinc-500">
                  Pos: ({selXCm} cm, {selYCm} cm)
                  <br />
                  Size: {selWCm} × {selHCm} cm
                </div>
                <button
                  type="button"
                  onClick={deleteSelection}
                  className="w-full py-1.5 rounded-md bg-rose-600/15 text-rose-500 hover:bg-rose-600/25 font-medium inline-flex items-center justify-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete Node
                </button>
              </div>
            ) : selectedEdge ? (
              <div className="space-y-3 text-xs">
                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Edge Label</label>
                  <input
                    value={selectedEdge.data?.label ?? selectedEdge.label ?? ''}
                    placeholder="e.g. Yes, No, scale..."
                    onChange={(e) => {
                      const val = e.target.value;
                      setEdges((eds) =>
                        eds.map((ed) =>
                          ed.id === selectedEdge.id
                            ? { ...ed, label: val || undefined, data: { ...ed.data, label: val || null } }
                            : ed
                        )
                      );
                    }}
                    className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Arrow Direction</label>
                  <div className="grid grid-cols-3 gap-1">
                    <button
                      type="button"
                      onClick={() => {
                        setEdges((eds) =>
                          eds.map((ed) =>
                            ed.id === selectedEdge.id
                              ? {
                                  ...ed,
                                  markerStart: undefined,
                                  markerEnd: { type: 'arrowclosed' },
                                  data: { ...ed.data, bidirectional: false },
                                }
                              : ed
                          )
                        );
                      }}
                      className={`py-1.5 rounded border text-[11px] font-mono transition-colors ${
                        !selectedEdge.data?.bidirectional
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'border-zinc-200 dark:border-white/10 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                      }`}
                      title="One-way arrow"
                    >
                      &rarr;
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const toSrc = { top: 'top-src', left: 'left-src', right: 'right', bottom: 'bottom', 'bottom-tgt': 'bottom', 'right-tgt': 'right' };
                        const toTgt = { 'top-src': 'top', 'left-src': 'left', right: 'right-tgt', bottom: 'bottom-tgt', top: 'top', left: 'left' };
                        setEdges((eds) =>
                          eds.map((ed) =>
                            ed.id === selectedEdge.id
                              ? {
                                  ...ed,
                                  source: ed.target,
                                  target: ed.source,
                                  sourceHandle: toSrc[ed.targetHandle] || 'bottom',
                                  targetHandle: toTgt[ed.sourceHandle] || 'top',
                                  markerStart: undefined,
                                  markerEnd: { type: 'arrowclosed' },
                                  data: { ...ed.data, bidirectional: false },
                                }
                              : ed
                          )
                        );
                      }}
                      className="py-1.5 rounded border border-zinc-200 dark:border-white/10 hover:bg-zinc-100 dark:hover:bg-zinc-800 text-[11px] font-mono transition-colors"
                      title="Reverse arrow direction"
                    >
                      &#8644; Flip
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEdges((eds) =>
                          eds.map((ed) =>
                            ed.id === selectedEdge.id
                              ? {
                                  ...ed,
                                  markerStart: { type: 'arrowclosed' },
                                  markerEnd: { type: 'arrowclosed' },
                                  data: { ...ed.data, bidirectional: true },
                                }
                              : ed
                          )
                        );
                      }}
                      className={`py-1.5 rounded border text-[11px] font-mono transition-colors ${
                        selectedEdge.data?.bidirectional
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'border-zinc-200 dark:border-white/10 hover:bg-zinc-100 dark:hover:bg-zinc-800'
                      }`}
                      title="Bidirectional arrow"
                    >
                      &harr;
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-mono text-zinc-500 mb-1">Line Style</label>
                  <select
                    value={selectedEdge.type || 'smoothstep'}
                    onChange={(e) => {
                      const val = e.target.value;
                      setEdges((eds) =>
                        eds.map((ed) => (ed.id === selectedEdge.id ? { ...ed, type: val } : ed))
                      );
                    }}
                    className="w-full px-2.5 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                  >
                    <option value="smoothstep">Orthogonal (Step)</option>
                    <option value="straight">Straight</option>
                    <option value="default">Curved (Bezier)</option>
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[11px] font-mono text-zinc-500 mb-1">From Side</label>
                    <select
                      value={selectedEdge.sourceHandle || 'bottom'}
                      onChange={(e) => {
                        const val = e.target.value;
                        setEdges((eds) =>
                          eds.map((ed) => (ed.id === selectedEdge.id ? { ...ed, sourceHandle: val } : ed))
                        );
                      }}
                      className="w-full px-2 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                    >
                      <option value="top-src">Top</option>
                      <option value="bottom">Bottom</option>
                      <option value="left-src">Left</option>
                      <option value="right">Right</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-mono text-zinc-500 mb-1">To Side</label>
                    <select
                      value={selectedEdge.targetHandle || 'top'}
                      onChange={(e) => {
                        const val = e.target.value;
                        setEdges((eds) =>
                          eds.map((ed) => (ed.id === selectedEdge.id ? { ...ed, targetHandle: val } : ed))
                        );
                      }}
                      className="w-full px-2 py-1.5 rounded-md border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900"
                    >
                      <option value="top">Top</option>
                      <option value="bottom-tgt">Bottom</option>
                      <option value="left">Left</option>
                      <option value="right-tgt">Right</option>
                    </select>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={deleteSelection}
                  className="w-full py-1.5 rounded-md bg-rose-600/15 text-rose-500 hover:bg-rose-600/25 font-medium inline-flex items-center justify-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete Edge
                </button>
              </div>
            ) : (
              <p className="text-xs text-zinc-500">Select a node or edge to edit its properties.</p>
            )}
          </aside>

          {/* Optional Live Preview Side Panel */}
          {previewPanel && (
            <aside className="w-80 border-l border-zinc-200 dark:border-white/[0.08] bg-white dark:bg-zinc-900 p-3 flex flex-col">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold">LaTeX Compile Preview</span>
                <button type="button" onClick={() => setPreviewPanel(false)} className="p-1 text-zinc-400 hover:text-zinc-200">
                  <X className="w-4 h-4" />
                </button>
              </div>
              {compileErr && (
                <div className="mb-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">
                  <strong>Compile error{compileErr.line ? ` (line ${compileErr.line})` : ''}:</strong> {compileErr.error}
                </div>
              )}
              <div className="flex-1 rounded-lg border border-zinc-200 dark:border-white/10 bg-white overflow-auto p-2 flex items-center justify-center">
                {compiling ? (
                  <Loader2 className="w-6 h-6 animate-spin text-indigo-500" />
                ) : previewSvg ? (
                  <div className="w-full" dangerouslySetInnerHTML={{ __html: previewSvg }} />
                ) : (
                  <span className="text-xs text-zinc-400">No preview yet</span>
                )}
              </div>
            </aside>
          )}
        </div>

        {/* Status Bar */}
        <footer className="px-4 py-1.5 border-t border-zinc-200 dark:border-white/[0.08] bg-zinc-50 dark:bg-zinc-950 flex items-center justify-between text-[11px] font-mono text-zinc-500">
          <span>
            {nodes.length} nodes &bull; {edges.length} edges &bull; Grid: 0.1 cm
          </span>
          <span>
            {selectedNode
              ? `${selectedNode.id}: (${selXCm} cm, ${selYCm} cm) • ${selWCm} × ${selHCm} cm`
              : 'Double-click node to edit label • Drag handles to connect'}
          </span>
        </footer>
      </div>

      {/* Get TikZ Code Modal */}
      {tikzModal !== null && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4" onClick={() => setTikzModal(null)}>
          <div className="w-full max-w-2xl rounded-xl border border-zinc-200 dark:border-white/10 bg-white dark:bg-zinc-900 p-4 space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-semibold">Generated TikZ Code</h4>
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
                    a.download = `${jobId}.tex`;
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

export function VisualEditorPage({ jobId, theme = 'dark', onBack }) {
  return (
    <ReactFlowProvider>
      <EditorCanvasInner jobId={jobId} theme={theme} onBack={onBack} />
    </ReactFlowProvider>
  );
}

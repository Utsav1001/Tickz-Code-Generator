import React, { useState, useEffect, useRef } from 'react';
import { Handle, Position, NodeResizer } from '@xyflow/react';

const SHAPE_STYLES = {
  start: 'rounded-full border-2 border-emerald-600 bg-emerald-50 text-slate-900 dark:bg-emerald-950/70 dark:text-emerald-100 dark:border-emerald-400',
  end: 'rounded-full border-2 border-emerald-600 bg-emerald-50 text-slate-900 dark:bg-emerald-950/70 dark:text-emerald-100 dark:border-emerald-400',
  terminal: 'rounded-full border-2 border-emerald-600 bg-emerald-50 text-slate-900 dark:bg-emerald-950/70 dark:text-emerald-100 dark:border-emerald-400',
  process: 'rounded-md border-2 border-sky-600 bg-sky-50 text-slate-900 dark:bg-sky-950/70 dark:text-sky-100 dark:border-sky-400',
  block: 'rounded-md border-2 border-zinc-500 bg-zinc-50 text-slate-900 dark:bg-zinc-800/90 dark:text-zinc-100 dark:border-zinc-400',
  operator: 'rounded border-2 border-zinc-500 bg-zinc-100 text-slate-900 text-xs font-mono dark:bg-zinc-800 dark:text-zinc-100 dark:border-zinc-400',
  circle: 'rounded-full border-2 border-emerald-600 bg-emerald-50 text-slate-900 dark:bg-emerald-950/70 dark:text-emerald-100 dark:border-emerald-400',
  text: 'border border-dashed border-transparent hover:border-zinc-400 bg-transparent text-zinc-900 dark:text-zinc-100',
};

export function DiagramNode({ id, data, selected }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(data?.label ?? '');
  const inputRef = useRef(null);

  useEffect(() => {
    setDraft(data?.label ?? '');
  }, [data?.label]);

  useEffect(() => {
    if (editing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [editing]);

  const shape = (data?.shapeType || 'process').toLowerCase();
  const commit = () => {
    setEditing(false);
    if (data?.onLabelChange && draft !== data?.label) {
      data.onLabelChange(id, draft);
    }
  };

  const renderBody = () => {
    if (editing) {
      return (
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commit();
            if (e.key === 'Escape') {
              setDraft(data?.label ?? '');
              setEditing(false);
            }
          }}
          className="w-full px-1.5 py-0.5 text-center text-xs bg-white/90 dark:bg-zinc-900 text-zinc-900 dark:text-zinc-100 border border-indigo-500 rounded outline-none"
        />
      );
    }
    return (
      <span className="text-xs font-medium leading-tight text-center break-words px-2 select-none">
        {data?.label || (shape === 'circle' ? '' : 'Node')}
      </span>
    );
  };

  return (
    <div
      className="relative w-full h-full flex items-center justify-center"
      onDoubleClick={(e) => {
        if (data?.locked) return;
        e.stopPropagation();
        setEditing(true);
      }}
    >
      <NodeResizer
        isVisible={selected && !data?.locked}
        minWidth={36}
        minHeight={36}
        lineClassName="border-indigo-500"
        handleClassName="w-2.5 h-2.5 bg-indigo-500 border border-white rounded-sm"
      />

      <Handle type="target" position={Position.Top} id="top" className="!w-2 !h-2 !bg-indigo-500" />
      <Handle type="source" position={Position.Top} id="top-src" className="!w-2 !h-2 !bg-indigo-500 opacity-0" />
      <Handle type="target" position={Position.Left} id="left" className="!w-2 !h-2 !bg-indigo-500" />
      <Handle type="source" position={Position.Left} id="left-src" className="!w-2 !h-2 !bg-indigo-500 opacity-0" />
      <Handle type="source" position={Position.Right} id="right" className="!w-2 !h-2 !bg-indigo-500" />
      <Handle type="target" position={Position.Right} id="right-tgt" className="!w-2 !h-2 !bg-indigo-500 opacity-0" />
      <Handle type="source" position={Position.Bottom} id="bottom" className="!w-2 !h-2 !bg-indigo-500" />
      <Handle type="target" position={Position.Bottom} id="bottom-tgt" className="!w-2 !h-2 !bg-indigo-500 opacity-0" />

      {shape === 'decision' ? (
        <div className="relative w-full h-full flex items-center justify-center">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 w-full h-full overflow-visible">
            <polygon
              points="50,2 98,50 50,98 2,50"
              className="fill-amber-50 dark:fill-amber-950/70 stroke-amber-500 dark:stroke-amber-400"
              strokeWidth="3"
            />
          </svg>
          <div className="relative z-10 px-3">{renderBody()}</div>
        </div>
      ) : shape === 'io' ? (
        <div className="relative w-full h-full flex items-center justify-center">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 w-full h-full overflow-visible">
            <polygon
              points="14,2 98,2 86,98 2,98"
              className="fill-sky-50 dark:fill-sky-950/70 stroke-sky-600 dark:stroke-sky-400"
              strokeWidth="3"
            />
          </svg>
          <div className="relative z-10 px-3">{renderBody()}</div>
        </div>
      ) : (
        <div
          className={`w-full h-full flex items-center justify-center shadow-xs transition-shadow ${
            SHAPE_STYLES[shape] || SHAPE_STYLES.process
          } ${selected ? 'ring-2 ring-indigo-500 ring-offset-1 dark:ring-offset-zinc-950' : ''}`}
        >
          {renderBody()}
        </div>
      )}
    </div>
  );
}

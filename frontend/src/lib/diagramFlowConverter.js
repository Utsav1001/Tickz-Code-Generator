// Pure conversion helpers between backend DiagramStructure JSON and React Flow state.
// Canvas mapping: 14.0 cm x 10.0 cm TikZ canvas at 60 px/cm = 840 x 600 px (0.1 cm = 6 px).

export const CANVAS_WIDTH_CM = 14.0;
export const CANVAS_HEIGHT_CM = 14.0;
export const PX_PER_CM = 60.0;
export const CANVAS_WIDTH_PX = CANVAS_WIDTH_CM * PX_PER_CM;   // 840
export const CANVAS_HEIGHT_PX = CANVAS_HEIGHT_CM * PX_PER_CM; // 840
export const GRID_SNAP_PX = 6; // 0.1 cm

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const round4 = (v) => Math.round(v * 10000) / 10000;

/**
 * Convert backend DiagramStructure JSON -> React Flow { nodes, edges }.
 */
export function diagramToReactFlow(structure) {
  const nodes = (structure?.nodes || []).map((n) => {
    let cxNorm = 0.5;
    let cyNorm = 0.5;
    let wNorm = n.size_class === 'small' ? 0.06 : 0.16;
    let hNorm = n.size_class === 'small' ? 0.06 : 0.09;

    if (n.bbox) {
      cxNorm = clamp01(Number(n.bbox.x ?? 0.5));
      cyNorm = clamp01(Number(n.bbox.y ?? 0.5));
      wNorm = Math.max(0.02, Math.min(1, Number(n.bbox.w ?? wNorm)));
      hNorm = Math.max(0.02, Math.min(1, Number(n.bbox.h ?? hNorm)));
    } else if (n.approx_position) {
      const px = Number(n.approx_position.x ?? 500);
      const py = Number(n.approx_position.y ?? 500);
      cxNorm = clamp01(px > 1.5 ? px / 1000 : px);
      cyNorm = clamp01(py > 1.5 ? py / 1000 : py);
    }

    const width = Math.max(36, Math.round(wNorm * CANVAS_WIDTH_PX));
    const height = Math.max(36, Math.round(hNorm * CANVAS_HEIGHT_PX));
    const x = Math.round(cxNorm * CANVAS_WIDTH_PX - width / 2);
    const y = Math.round(cyNorm * CANVAS_HEIGHT_PX - height / 2);

    return {
      id: String(n.id),
      type: 'diagramNode',
      position: { x, y },
      width,
      height,
      style: { width, height },
      data: {
        label: n.label ?? '',
        shapeType: n.type || 'process',
        sizeClass: n.size_class ?? null,
      },
    };
  });

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  const edges = (structure?.edges || []).map((e, idx) => {
    const bidir = Boolean(e.bidirectional);
    const lbl = e.label ?? null;
    const srcNode = nodeMap.get(String(e.from_id));
    const tgtNode = nodeMap.get(String(e.to_id));

    let sourceHandle = 'bottom';
    let targetHandle = 'top';

    if (srcNode && tgtNode) {
      const sx = srcNode.position.x + (srcNode.width || 120) / 2;
      const sy = srcNode.position.y + (srcNode.height || 54) / 2;
      const tx = tgtNode.position.x + (tgtNode.width || 120) / 2;
      const ty = tgtNode.position.y + (tgtNode.height || 54) / 2;
      const dx = tx - sx;
      const dy = ty - sy;

      if (dy < -25) {
        // Upward / loopback edge
        sourceHandle = 'top-src';
        targetHandle = dx > 25 ? 'left' : dx < -25 ? 'right-tgt' : 'bottom-tgt';
      } else if (Math.abs(dx) > Math.abs(dy) * 0.9) {
        // Horizontal / side-branch edge
        sourceHandle = dx < 0 ? 'left-src' : 'right';
        targetHandle = dx < 0 ? 'right-tgt' : 'left';
      }
    }

    return {
      id: `e_${idx}_${e.from_id}_${e.to_id}`,
      source: String(e.from_id),
      target: String(e.to_id),
      sourceHandle,
      targetHandle,
      type: 'smoothstep',
      label: lbl || undefined,
      markerEnd: { type: 'arrowclosed' },
      ...(bidir ? { markerStart: { type: 'arrowclosed' } } : {}),
      data: {
        label: lbl,
        bidirectional: bidir,
      },
    };
  });

  return { nodes, edges };
}

/**
 * Convert React Flow { nodes, edges } -> backend DiagramStructure JSON.
 */
export function reactFlowToDiagram(rfNodes, rfEdges, diagramType = 'flowchart') {
  const nodes = (rfNodes || []).map((n) => {
    const wPx = Number(n.measured?.width ?? n.width ?? n.style?.width ?? 134);
    const hPx = Number(n.measured?.height ?? n.height ?? n.style?.height ?? 54);
    const cxPx = Number(n.position?.x ?? 0) + wPx / 2;
    const cyPx = Number(n.position?.y ?? 0) + hPx / 2;

    const xNorm = round4(clamp01(cxPx / CANVAS_WIDTH_PX));
    const yNorm = round4(clamp01(cyPx / CANVAS_HEIGHT_PX));
    const wNorm = round4(Math.max(0.01, Math.min(1, wPx / CANVAS_WIDTH_PX)));
    const hNorm = round4(Math.max(0.01, Math.min(1, hPx / CANVAS_HEIGHT_PX)));

    return {
      id: String(n.id),
      type: n.data?.shapeType || 'process',
      label: n.data?.label ?? '',
      approx_position: {
        x: Math.round(xNorm * 10000) / 10,
        y: Math.round(yNorm * 10000) / 10,
      },
      bbox: {
        x: xNorm,
        y: yNorm,
        w: wNorm,
        h: hNorm,
      },
      size_class: n.data?.sizeClass ?? null,
    };
  });

  const edges = (rfEdges || []).map((e) => {
    const rawLbl = e.data?.label !== undefined ? e.data.label : e.label;
    const lbl = rawLbl !== undefined && rawLbl !== null && String(rawLbl).trim() !== ''
      ? String(rawLbl)
      : null;
    return {
      from_id: String(e.source),
      to_id: String(e.target),
      label: lbl,
      bidirectional: Boolean(e.data?.bidirectional),
    };
  });

  return {
    diagram_type: diagramType === 'block_diagram' ? 'block_diagram' : 'flowchart',
    nodes,
    edges,
  };
}

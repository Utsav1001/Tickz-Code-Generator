import test from 'node:test';
import assert from 'node:assert/strict';
import { diagramToReactFlow, reactFlowToDiagram } from './diagramFlowConverter.js';

test('lossless round-trip for flowchart structure', () => {
  const original = {
    diagram_type: 'flowchart',
    nodes: [
      {
        id: 'start',
        type: 'start',
        label: 'START',
        approx_position: { x: 500, y: 150 },
        bbox: { x: 0.5, y: 0.15, w: 0.2, h: 0.1 },
        size_class: null,
      },
      {
        id: 'cond',
        type: 'decision',
        label: 'x > 0',
        approx_position: { x: 500, y: 450 },
        bbox: { x: 0.5, y: 0.45, w: 0.2, h: 0.12 },
        size_class: null,
      },
      {
        id: 'end',
        type: 'end',
        label: 'END',
        approx_position: { x: 500, y: 800 },
        bbox: { x: 0.5, y: 0.8, w: 0.2, h: 0.1 },
        size_class: null,
      },
    ],
    edges: [
      { from_id: 'start', to_id: 'cond', label: null, bidirectional: false },
      { from_id: 'cond', to_id: 'end', label: 'Yes', bidirectional: false },
    ],
  };

  const { nodes, edges } = diagramToReactFlow(original);
  const roundTripped = reactFlowToDiagram(nodes, edges, original.diagram_type);

  assert.equal(roundTripped.diagram_type, original.diagram_type);
  assert.equal(roundTripped.nodes.length, original.nodes.length);
  assert.deepEqual(roundTripped.edges, original.edges);

  for (let i = 0; i < original.nodes.length; i++) {
    const a = original.nodes[i];
    const b = roundTripped.nodes[i];
    assert.equal(b.id, a.id);
    assert.equal(b.type, a.type);
    assert.equal(b.label, a.label);
    assert.equal(b.size_class, a.size_class);
    assert.ok(Math.abs(b.bbox.x - a.bbox.x) <= 0.002);
    assert.ok(Math.abs(b.bbox.y - a.bbox.y) <= 0.002);
    assert.ok(Math.abs(b.bbox.w - a.bbox.w) <= 0.002);
    assert.ok(Math.abs(b.bbox.h - a.bbox.h) <= 0.002);
  }
});

test('lossless round-trip for block_diagram with bidirectional edges and operator sizes', () => {
  const original = {
    diagram_type: 'block_diagram',
    nodes: [
      {
        id: 'q',
        type: 'block',
        label: '$Q$',
        approx_position: { x: 150, y: 250 },
        bbox: { x: 0.15, y: 0.25, w: 0.1, h: 0.2 },
        size_class: 'large',
      },
      {
        id: 'dot',
        type: 'operator',
        label: '$\\cdot$',
        approx_position: { x: 400, y: 500 },
        bbox: { x: 0.4, y: 0.5, w: 0.06, h: 0.08 },
        size_class: 'small',
      },
    ],
    edges: [
      { from_id: 'q', to_id: 'dot', label: 'Cmd', bidirectional: true },
    ],
  };

  const { nodes, edges } = diagramToReactFlow(original);
  const roundTripped = reactFlowToDiagram(nodes, edges, original.diagram_type);

  assert.equal(roundTripped.diagram_type, 'block_diagram');
  assert.deepEqual(roundTripped.edges, original.edges);
  assert.equal(roundTripped.nodes[0].type, 'block');
  assert.equal(roundTripped.nodes[0].size_class, 'large');
  assert.equal(roundTripped.nodes[1].type, 'operator');
  assert.equal(roundTripped.nodes[1].size_class, 'small');
});

# SVG Performance Ceiling & When to Switch to Canvas/WebGL

Rule of thumb from production: **SVG is fine up to ~500 visible nodes and
~3,000 visible edges**. Past that, pan/zoom becomes janky (>100ms
per-frame), and `mousemove` events on individual nodes start dropping.

## Empirical breakpoints

| Nodes (visible) | Edges (visible) | Renderer | Notes |
|---|---|---|---|
| < 200 | < 1,000 | SVG | Best, full CSS/React support |
| 200-500 | 1,000-3,000 | SVG | OK, watch `onMouseMove` perf |
| 500-1,000 | 3,000-10,000 | Canvas (PixiJS) | Switch here |
| 1,000-10,000 | 10,000-50,000 | Canvas + level-of-detail | Hide small nodes when zoomed out |
| 10,000+ | 50,000+ | WebGL (sigma.js, regl-graph) | Force layout in Web Worker |

## Performance tips for staying in SVG

1. **`useMemo` the layout** — force simulation is O(n²) per iter, never
   recompute unless `papers` or `edges` actually changed.

2. **Filter edges aggressively** — most graphs have 80% weak edges. Show
   only `edges.filter(e => e.weight > 1.5)` by default, offer "show all"
   in legend.

3. **Use `<g>` with `transform`**, not per-element `cx` updates on every
   pan/zoom. Pan = update one transform attr, not 800 attributes.

4. **Hide nodes when zoomed out** — at `zoom < 0.5`, replace circles
   with a `<circle r="2" fill="..." />` aggregate, or hide entirely
   and rely on edges to convey structure.

5. **CSS `will-change: transform`** on the pan/zoom group — hint the
   browser to GPU-promote the layer. Saves ~5ms per frame.

6. **Avoid `framer-motion` on graph elements** — every `motion.circle`
   adds a per-element RAF listener. For 80 nodes it's fine; for 500+,
   plain `<circle>` and animate `cx`/`cy` directly with refs.

## Diagnosing "the graph is slow"

```js
// In the browser console while interacting with the graph
performance.measure('frame', 'frame-start');
// or just:
console.time('drag-frame');
// ... drag handler ...
console.timeEnd('drag-frame');
```

If `drag-frame` > 16ms (60fps), the graph is jank-prone. If > 33ms, it's
already visibly laggy. Profile from there:
- `mousemove` handler → check it's not iterating all nodes
- React re-render count → should be 0 during pan
- DOM size → check `document.querySelectorAll('circle').length`

## When SVG *can't* work

- **Hierarchical trees > 1,000 nodes** → use d3-hierarchy + Canvas
- **Graphs with physics/animation beyond simple forces** → use matter.js or rapier (WebGL)
- **Time-evolving graphs** → use a Canvas-based timeline renderer
- **Mobile-first** → Canvas is much more battery-friendly for continuous interaction

## Migration path

If you start in SVG and need to upgrade:

1. Extract the layout math (`simulateLayout`) into a pure function — no React, no DOM
2. Move that function to a Web Worker
3. Replace the SVG `<g>` with a Canvas (or WebGL) renderer that consumes the same `nodes`/`edges` arrays
4. Pan/zoom transforms apply the same way (translate + scale)

The data model (`GraphNode[]` + `GraphEdge[]`) is renderer-agnostic. Only
the `<circle>` and `<line>` elements change.

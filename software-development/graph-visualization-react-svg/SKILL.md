---
name: graph-visualization-react-svg
version: 1.0.0
description: |
  Build interactive node-link graphs in React with SVG. Covers force-directed
  layout with NaN/div-by-zero hardening, pan + zoom (mouse + wheel + touch),
  clustering (k-means / community detection), node selection with side panels,
  edge bundling & color coding by type, and Obsidian-style "cluster overview →
  drill-in" navigation. Load when: building citation networks, relationship
  graphs, dependency graphs, knowledge maps, or any "Obsidian graph view"–
  style component, or when debugging NaN/empty SVG render issues after a
  force layout update.
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
---

# Graph Visualization in React with SVG

Build interactive node-link graphs in React. Two patterns ship together:
**force-directed layout** (no external deps) and **Obsidian-style overview +
drill-in** (the user's #1 request when they see flat force graphs).

## When to use

- Citation / reference network (literature, papers, patents)
- Knowledge graph (Obsidian-like)
- Dependency / call graph between modules
- Cluster / community visualization
- Any "give me an interactive map of relationships" UI

Do NOT use for: bar/line/scatter charts (use a chart lib), 3D graphs (use
three.js or a WebGL graph lib), or graphs > 5k nodes (use a canvas/WebGL
renderer — SVG will chug).

## Recipe: Force-Directed Layout (with NaN hardening)

The single biggest pitfall in any force layout: **`0 * Infinity = NaN`**
propagates everywhere. The classic `Math.sqrt(d) || 0.01` guard is NOT
enough — when two nodes have the same position, `distSq=0`, repulsion
becomes `Infinity`, and `0 * Infinity = NaN`. This silently propagates
into `cx`, `cy`, `x1`, `y1` of every node and edge. Result: 80 circles
all rendered with `cx="NaN"` and the user sees an empty SVG.

**The fix — three guards, all three required:**

```ts
// 1. After each force step: only apply force if dist is above MIN_DIST
const MIN_DIST = 2;
for (const [a, b] of pairs) {
  const dx = a.x - b.x;
  const dy = a.y - b.y;
  const distSq = dx*dx + dy*dy;
  const dist = Math.sqrt(distSq);
  if (dist < MIN_DIST) continue;  // ← KEY: skip, don't try to normalize
  const force = REPULSION * alpha / distSq;
  a.vx += (dx / dist) * force;
  b.vx -= (dx / dist) * force;
  // ...
}

// 2. After integration: clamp velocity & position to finite ranges
for (const n of nodes) {
  n.vx = Math.max(-MAX_V, Math.min(MAX_V, n.vx));
  n.vy = Math.max(-MAX_V, Math.min(MAX_V, n.vy));
  if (!isFinite(n.x) || !isFinite(n.y)) { n.x = w/2; n.y = h/2; n.vx = 0; n.vy = 0; }
  n.x = Math.max(MIN_X, Math.min(MAX_X, n.x));
  n.y = Math.min(MAX_Y, Math.max(MIN_Y, n.y));
}

// 3. Always: alpha dampens (1 - iter/ITERATIONS) so forces decay
const alpha = 1 - iter / ITERATIONS;
```

**Recommended parameters (80 nodes, 700x500 viewBox):**

| Param | Value | Why |
|---|---|---|
| `ITERATIONS` | 60 | 80-100 wastes CPU; 60 converges nicely |
| `REPULSION` | 1800 | Higher = more spread, but can blow up |
| `ATTRACTION` (per edge) | 0.05 | Tune to edge count |
| `CENTER_GRAVITY` | 0.005 | Gentle pull to viewBox center |
| `DAMPING` | 0.85 | Velocity multiplier per iter |
| `MIN_DIST` | 2 | Below this, skip the force calc entirely |
| `MAX_V` | 50 | Velocity cap (prevents runaway) |

If you have > 200 nodes, switch to Barnes-Hut (quadtree) — O(n log n) instead
of O(n²). Otherwise, 80 nodes @ 60 iter = 4,800 node-pairs per step × 60 =
288,000 ops, which completes in <100ms in modern V8.

## Recipe: Pan + Zoom (Obsidian-style)

Three state vars + three handlers + a transform group. The `g` wraps
everything that should be pan/zoomed.

```tsx
const [pan, setPan] = useState({ x: 0, y: 0 });
const [zoom, setZoom] = useState(1);
const dragRef = useRef<{ startX: number; startY: number; panX: number; panY: number } | null>(null);

const onWheel = (e: React.WheelEvent) => {
  e.preventDefault();
  const rect = svgRef.current!.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  // Zoom anchored at mouse position
  const factor = e.deltaY < 0 ? 1.1 : 1/1.1;
  const newZoom = Math.max(0.3, Math.min(4, zoom * factor));
  // Adjust pan so the point under cursor stays under cursor
  const dx = (mx - pan.x) * (newZoom / zoom - 1);
  const dy = (my - pan.y) * (newZoom / zoom - 1);
  setZoom(newZoom);
  setPan({ x: pan.x - dx, y: pan.y - dy });
};

const onMouseDown = (e: React.MouseEvent) => {
  if (e.target !== svgRef.current && !(e.target as Element).classList.contains('canvas-bg')) return;
  dragRef.current = { startX: e.clientX, startY: e.clientY, panX: pan.x, panY: pan.y };
};

const onMouseMove = (e: React.MouseEvent) => {
  if (!dragRef.current) return;
  setPan({ x: dragRef.current.panX + (e.clientX - dragRef.current.startX),
           y: dragRef.current.panY + (e.clientY - dragRef.current.startY) });
};

<svg ref={svgRef} onWheel={onWheel} onMouseDown={onMouseDown} onMouseMove={onMouseMove}>
  <g transform={`translate(${pan.x} ${pan.y}) scale(${zoom})`}>
    {/* nodes & edges here */}
  </g>
</svg>
```

**Pitfall:** `onWheel`'s `preventDefault()` is a passive-listener
violation. Use `onWheel` as a React prop (it auto-attaches passive=false on
React 17+), OR add the listener manually with `{passive: false}`.

## Recipe: K-Means Clustering (or "k-means-by-attribute")

You don't need a real ML clustering. For a knowledge graph, bucket papers
by `(journal, decade)` — the result looks like natural clusters.

```ts
function clusterPapers(papers: Paper[], attrs: (p: Paper) => string[]): Cluster[] {
  const groups = new Map<string, Paper[]>();
  for (const p of papers) {
    const key = attrs(p).join('|');
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(p);
  }
  const clusters: Cluster[] = [];
  for (const [key, group] of groups) {
    if (group.length >= 2) {
      clusters.push({ id: key, label: key.split('|')[0], papers: group });
    } else {
      // Tiny groups → merge into "Other" cluster
      const other = clusters.find(c => c.id === '__other__');
      if (other) other.papers.push(...group);
      else clusters.push({ id: '__other__', label: 'Other', papers: [...group] });
    }
  }
  return clusters;
}
```

**Two-level rendering pattern (the Obsidian magic):**

1. **Overview view (default)**: show 8-12 super-nodes, one per cluster.
   Size = `Math.sqrt(paperCount) * 12`, color = top journal/category.
2. **Drill-in view (on click)**: switch to showing the 5-15 child papers
   of that cluster, with intra-cluster edges.
3. **← Back to Overview button** resets state.

This is what users mean by "Obsidian-style". A flat force graph with 80
nodes looks like spaghetti; a cluster overview looks like a map.

## Recipe: Edge Color & Width by Type

```ts
const EDGE_STYLES: Record<EdgeType, { color: string; weight: number; opacity: number }> = {
  shared_pdb:    { color: '#c96442', weight: 3.0, opacity: 0.6 },  // strong signal
  shared_journal:{ color: '#d4a017', weight: 2.0, opacity: 0.45 },
  shared_author: { color: '#7c5cbf', weight: 2.0, opacity: 0.45 },
  same_year:     { color: '#2d8f8f', weight: 1.0, opacity: 0.25 },
};
```

Always provide a **legend with click-to-toggle** for each edge type. Users
hate being unable to hide "noisy" edges. Render the legend as colored
chips that match the line colors exactly.

## Recipe: Node Click → Scroll to Detail (cross-component)

When the user clicks a node, you usually want to scroll a sibling list to
the corresponding item. Don't pass React refs across component trees — use
`document.getElementById`:

```tsx
// On the node side (in the graph):
onClick={() => onSelectPaper(paper.pmid)}

// The handler (in the parent view):
onSelectPaper={(pmid) => {
  document.getElementById(`paper-${pmid}`)
    ?.scrollIntoView({ behavior: 'smooth', block: 'center' });
}}

// On the paper card / list item:
<div id={`paper-${paper.pmid}`} data-pmid={paper.pmid}>...</div>
```

## Verifying the Build Actually Contains Your Code

**Pitfall:** when you grep the bundled JS for `ITERATIONS = 80` or a
function name, you get **0 hits** even though your code shipped. Why:
**the JS is minified, comments are stripped, and symbol names are
mangled**. The constant `ITERATIONS` becomes some single-letter name.

**The fix: grep for string literals that would only appear in the new
code** — those are NOT mangled and stay verbatim.

```bash
# WRONG — symbol name, will be mangled in minified output
grep -c "ITERATIONS = 80" .next/standalone/.next/server/app/page.js
# → 0  (false negative — but the code IS there)

# RIGHT — string literal, preserved through minification
grep -c "Same Journal" .next/standalone/.next/static/chunks/*.js
# → 1  (true positive)

# Also good: regex patterns, error messages, public-facing text
grep -c "Coulomb-like\|Hooke-like" .next/standalone/.next/server/app/page.js
# → 0 (comments stripped, but strings inside template literals survive)
```

**Rule of thumb for "is my code in the build?":**
- ✅ Grep for strings rendered to UI (button labels, error messages, headings)
- ✅ Grep for unique regex literals
- ❌ Don't grep for `const NAME = value` patterns (constant names get mangled)
- ❌ Don't grep for comments (stripped in prod builds)

If grep returns 0 for everything, the build is genuinely stale — go
back to `npx next build` and check the build log for errors.

## Common Pitfalls

### Edges look invisible / light grey

You're rendering 3,000+ edges at full opacity. Either:
- Drop strokeOpacity to 0.15-0.35
- Add a `edges.length > 1000` → further reduce opacity
- Filter by weight: only show edges with weight > threshold
- Provide the legend toggle (see above)

### Nodes overlap on every cluster

REPULSION too low. Try 1800 → 2500. Or:
- Lower node count (top 20 by degree, not top 80 by IF)
- Increase `idealEdgeLength` (attraction = 0.04, length = 120)
- Add more iterations (60 → 100)

### Force simulation runs every render (animation in DevTools)

You're not memoizing. Wrap the layout in `useMemo` keyed on `[papers,
edges]`. Force simulation is O(n²) per iteration — 80 nodes × 60 iter
× every render = jank.

### Click target too small on small nodes

`r="4"` circles are hard to click. Add a transparent hit-target circle:
```tsx
<circle r="4" fill="..." onClick={...} />
<circle r="14" fill="transparent" onClick={...} />  {/* hit target */}
```

### Wheel zoom hijacks page scroll

If the graph isn't full-viewport, you must `e.stopPropagation()` on the
wheel handler, AND set CSS `touch-action: none` on the SVG.

## Files

- `references/force-layout-params.md` — tuned parameter sets for common graph sizes
- `references/svg-perf-ceiling.md` — when to switch from SVG to Canvas/WebGL

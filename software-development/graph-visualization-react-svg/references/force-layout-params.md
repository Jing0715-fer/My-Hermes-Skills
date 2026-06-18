# Force Layout Parameter Sets

Tuned starting points for common graph sizes. **Always validate in browser
vision** — adjust by ±30% if nodes overlap or edges are too sparse.

## 20 nodes, sparse (~50 edges)
- `ITERATIONS`: 50
- `REPULSION`: 800
- `ATTRACTION`: 0.04
- `CENTER_GRAVITY`: 0.01
- `DAMPING`: 0.9
- `MIN_DIST`: 3
- `MAX_V`: 30
- `idealEdgeLength`: 100

## 80 nodes, medium density (~3,500 edges) — *pdb-tracker-web default*
- `ITERATIONS`: 60
- `REPULSION`: 1800
- `ATTRACTION`: 0.05
- `CENTER_GRAVITY`: 0.005
- `DAMPING`: 0.85
- `MIN_DIST`: 2
- `MAX_V`: 50
- `idealEdgeLength`: 90
- viewBox: 800x500
- `strokeOpacity`: 0.15-0.35 (per edge type)

## 200 nodes, dense (~15,000 edges)
- Switch to Barnes-Hut (O(n log n)) — vanilla O(n²) takes ~3s per layout
- `REPULSION`: 3500
- `idealEdgeLength`: 80
- Consider filtering edges by weight before render
- viewBox: 1200x800

## 1,000+ nodes
- **Don't use SVG.** Use Canvas (PixiJS / Konva) or WebGL (sigma.js / three.js)
- SVG will hit 5fps+ jank on pan/zoom past ~500 visible nodes
- Use a force layout in Web Worker to keep main thread free

## Quick diagnosis chart

| Symptom | Cause | Fix |
|---|---|---|
| All `cx="NaN"` | Force blow-up, no MIN_DIST guard | Add `if (dist < MIN_DIST) continue` |
| Nodes at viewBox edge | Center gravity too weak or REPULSION too high | Bump CENTER_GRAVITY to 0.01, lower REPULSION |
| Nodes overlap into a blob | REPULSION too low | Double REPULSION (1800 → 3600) |
| Layout never settles | DAMPING too close to 1, or ITERATIONS too few | DAMPING 0.85, ITERATIONS 60+ |
| Edges visible but no nodes | Nodes' `r=0` due to NaN scale | Add `if (isFinite(size)) r = size; else r = 4` |
| Slow on every re-render | Layout runs in render body, not useMemo | `useMemo(() => simulateLayout(...), [papers, edges])` |

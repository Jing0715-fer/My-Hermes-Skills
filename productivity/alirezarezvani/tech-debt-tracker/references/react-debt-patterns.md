# React/Next.js Specific Debt Patterns

Patterns specific to React and Next.js applications that don't fit standard taxonomy but represent meaningful code quality debt.

## 1. set-state-in-effect (High Impact)

**Pattern**: Calling `setState` synchronously inside `useEffect`.

```tsx
// ❌ Debt
useEffect(() => {
  setMounted(true);
}, []);

useEffect(() => {
  setEntities([]);
  setLigandCodes([]);
  setEntityColors({});
}, [pdbId]);
```

**Why it matters**: Triggers cascading renders. React warns this hurts performance and indicates the state sync logic belongs elsewhere.

**When acceptable**: NONE in production code — the pattern is always a debt signal.

**Fix patterns**:
```tsx
// Fix A: useState functional init (for one-time state like `mounted`)
const [mounted, setMounted] = useState(false);
// No useEffect needed — derive from render instead or use useSyncExternalStore

// Fix B: key-driven remount (for state resets on prop change)
// Parent: <Viewer key={pdbId} />
// Child: state auto-resets on remount — no useEffect needed

// Fix C: useRef for imperative state (when you need a value across renders but don't trigger re-render)
// const prevPdbId = useRef<string>();
// if (prevPdbId.current !== pdbId) { prevPdbId.current = pdbId; /* imperative ops */ }
```

## 2. rules-of-hooks Violations (Critical)

**Pattern**: Calling `useMemo`/`useCallback`/`useState` after a conditional `return`.

```tsx
if (loading) return <Skeleton />;

const weekFolderData = useMemo(() => { ... }, [entries, snapshots]); // ESLint: rules-of-hooks
```

**Why it matters**: Violates React's rules of hooks. In development React calls hooks in undefined order — causes unpredictable behavior and potential crashes. Strict Mode exposes this.

**Fix patterns**:
```tsx
// Fix: hoist all hooks before any conditional returns
const weekFolderData = useMemo(() => { ... }, [entries, snapshots]);
const dashboardStats = useMemo(() => { ... }, [litGroups, entries]);

// ... ALL hooks go here, unconditionally ...

if (loading) return <Skeleton />;

// ... render uses hooks ...
```

**Important**: This is NOT just a lint warning — it's a correctness bug. Always fix immediately.

## 3. Refs During Render (High)

**Pattern**: Accessing `ref.current` during render.

```tsx
// In JSX or at render top-level
<div ref={myRef}>{ref.current.someProperty}</div>
```

**Why it matters**: Refs should only be accessed in event handlers and effects. During render, the DOM may not be mounted yet — causes `TypeError: Cannot read properties of null`.

**Fix patterns**:
```tsx
// Fix A: use useEffect + state to capture ref value
const [refValue, setRefValue] = useState(null);
useEffect(() => {
  setRefValue(myRef.current?.someProperty ?? null);
}, []);

// Fix B: use useCallback ref pattern
const setRef = useCallback((node) => {
  if (node) setValue(node.offsetWidth);
}, []);
```

## 4. dangerouslySetInnerHTML Without Escape (Critical)

**Pattern**: `dangerouslySetInnerHTML` without prior HTML escaping.

```tsx
// ❌ Debt
<div dangerouslySetInnerHTML={{ __html: untrustedInput }} />

// ✅ Fixed
import { escapeHtml } from '@/lib/pdb-utils';
<div dangerouslySetInnerHTML={{ __html: escapeHtml(untrustedInput) }} />
```

## 5. reactStrictMode: false

**Why it matters**: React Strict Mode double-invokes effects in development to surface these exact patterns. Disabling it hides debt that would otherwise surface during development.

```tsx
// next.config.ts
module.exports = {
  reactStrictMode: true,  // ✅ enabled
}
```

## 6. Missing Error Boundary

**Pattern**: Component throws error, no ErrorBoundary above it.

```tsx
// ❌ Debt
function MyComponent() {
  if (!data) throw new Error('data missing'); // crashes entire app
}

// ✅ Fixed: wrap with ErrorBoundary
<ErrorBoundary fallback={<ErrorMessage />}>
  <MyComponent />
</ErrorBoundary>
```

## 7. next.config reactStrictMode false

Disables double-invoke of effects in development — hides set-state-in-effect, rules-of-hooks violations.

## Debt Scoring Weights

| Pattern | Severity | Effort | Priority |
|---------|----------|--------|----------|
| rules-of-hooks | 9 | S | P0 |
| dangerouslySetInnerHTML | 9 | S | P0 |
| set-state-in-effect (core) | 7 | M | P1 |
| refs-during-render | 7 | M | P1 |
| reactStrictMode: false | 6 | XS | P2 |
| missing error boundary | 6 | S | P2 |

Effort: XS=<1h, S=1d, M=3d, L=1w+
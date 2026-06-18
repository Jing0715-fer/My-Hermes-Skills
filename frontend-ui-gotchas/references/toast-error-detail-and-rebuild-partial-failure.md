# Toast Error Detail Pattern + Rebuild Partial Failure

## 37. Custom Toast `success` Variant Must Be Mapped to `default`

**Symptom:** Toast notifications with `variant: 'success'` render with default styling.

**Root cause:** The custom toast hook accepts `'success'` but Radix Toast only supports `'default'`/`'destructive'`.

**Fix — map in Toaster:**
```tsx
const mapVariant = (v: string | undefined) => {
  if (v === 'destructive') return 'destructive' as const
  return 'default' as const
}
```

---

## 38. Error Detail Dialog — Click Toast to Expand Full Error

**Pattern:** Store full error in toast `detail` field, click opens dialog with copy button.

See `references/toast-error-detail-and-rebuild-partial-failure.md` for full code.

---

## 39. Rebuild Partial Failure Aggregation

**Pattern:** Collect individual env rebuild errors, report aggregated status (all success / partial / all failed).

See `references/toast-error-detail-and-rebuild-partial-failure.md` for full code.

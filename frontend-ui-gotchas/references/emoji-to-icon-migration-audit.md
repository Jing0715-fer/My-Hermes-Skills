# Emoji-to-Icon Migration Audit Checklist

When a UI migrates from emoji-as-state to lucide-react key + icon-map, the picker
side is the obvious part. The less-obvious part: every other site that rendered
the variable directly will now leak the **key string** at whatever font size the
slot was using.

## The bug, in one line

```tsx
// before
const [icon, setIcon] = useState('💻')
<span className="text-xl shrink-0">{icon}</span>  // renders 💻 at 20px — fine

// after (picker migrated, consumer site NOT migrated)
const [icon, setIcon] = useState('monitor')  // key string, not a glyph
<span className="text-xl shrink-0">{icon}</span>  // renders "monitor" at 20px — broken
```

## Audit steps

Run each of these greps on the project after migrating the picker:

### 1. Find every direct `{stateVar}` render site

```bash
# Replace `icon` with the actual state variable name.
# Look in JSX/TSX files only, skip node_modules / .next / dist.
grep -rn "{icon}" src/ --include="*.tsx" --include="*.jsx"
grep -rn "{deviceIcon}" src/ --include="*.tsx" --include="*.jsx"
grep -rn "{selectedEmoji}" src/ --include="*.tsx" --include="*.jsx"
```

For every match, check: is this rendering the visual directly? If yes, the
consumer needs to resolve the key through the icon map:

```tsx
{(() => {
  const entry = DEVICE_ICONS.find((d) => d.key === icon)
  const Icon = entry?.Icon ?? Monitor  // fallback so missing keys don't crash
  return <Icon className="h-5 w-5 shrink-0 text-muted-foreground" />
})()}
```

### 2. Find dead strip-emoji code

```bash
grep -rn "p{Emoji" src/ --include="*.tsx" --include="*.ts"
grep -rn "Extended_Pictographic" src/ --include="*.tsx" --include="*.ts"
```

Common dead code patterns:
- `name.replace(/^\p{Emoji_Presentation}…\s*/u, '')` in `useState` initializer
- `name.match(/^(\p{Emoji_Presentation}|…)/u)` in edit-mode prefill
- `name.split(' ').filter((t) => !/\p{Emoji}/u.test(t))` in display logic

All of these were stripping a leading emoji from the entity's name string.
After migration, the icon is stored separately and the name never has a
leading emoji. The strip is dead code and should be deleted (or it will
silently break the next time a non-emoji character that happens to be in
the Emoji range gets typed into the name field).

### 3. Verify model field persistence

```bash
# Check the TypeScript interface for the entity
grep -n "interface Device" src/app/page.tsx
# Does it have icon?: string? If not, the model doesn't persist the icon
# separately — the form's onSubmit is probably prepending it to name.
```

If the model doesn't have an `icon` field, add one. Then update:

```ts
// onSubmit payload — pass icon separately
onSubmit({ name: name.trim(), ..., icon })
// NOT: onSubmit({ name: `${icon} ${name}`.trim(), ... })
```

### 4. Verify the form initializer for edit mode

```tsx
// Edit mode prefill — should read device.icon, NOT strip emoji from name
const [icon, setIcon] = React.useState(() => {
  if (mode === 'edit' && device) {
    return device.icon || 'monitor'  // direct field read
  }
  return 'monitor'
})
```

If the original code did `device.name.match(/^\p{Emoji}/u)?.[0] ?? '💻'`, that
whole initializer needs to be replaced with the direct field read above.

### 5. Browser smoke test

Open the page in a browser, then in DevTools console:

```js
// Replace `icon` with the actual state var, scoped to the right component
const iconValue = 'monitor'  // any valid key
const leaks = Array.from(document.querySelectorAll('*')).filter((e) => {
  return e.children.length === 0 && e.textContent.trim() === iconValue
})
console.log('Leaked render sites:', leaks.length, leaks.map((e) => e.tagName))
```

If the count is > 0, those are render sites that need the icon-map lookup fix.

### 6. Verify no emoji strings remain in the state initializer

```bash
# After migration, the default value should be a key, not an emoji
grep -rn "useState(.*'💻'\|useState(.*\"💻\"" src/ --include="*.tsx"
grep -rn "useState(.*='🟢'\|useState(.*=\"🟢\"" src/ --include="*.tsx"
```

Any hit means there's a fallback that defaults to a literal emoji somewhere
— the picker migration missed this branch.

## Common render sites that get missed

| Where the icon used to live          | How to fix it                            |
|--------------------------------------|------------------------------------------|
| Leading slot in a Name input         | Resolve key → Icon component, h-5 w-5    |
| Avatar in a card header              | Same lookup, maybe with ring/border      |
| Status badge / dot                   | Map `online/offline/error` to Icon variants (CircleDot, AlertTriangle) |
| Tab icon / list bullet               | Map to lucide; if just a color, use `<CircleDot fill=...>` |
| Dropdown menu item icon              | Map to lucide; consumers don't change   |
| Sub-label like "(💻 local)"          | Drop the emoji, just say "(local)"       |

## Once the audit passes

- Commit the migration as a single commit (or split: picker + consumer fix if independent)
- The previous entry (#36) covers the picker side; this one covers the consumer side
- Both entries are referenced by `references/scripts/audit-emoji-icon-migration.sh` (TODO if volume justifies)

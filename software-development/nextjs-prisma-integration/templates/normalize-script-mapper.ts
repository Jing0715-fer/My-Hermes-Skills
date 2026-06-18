// Template: normalize Prisma Script row -> frontend Script type
// Drop into src/app/api/scripts/route.ts (GET handler), and the inverse-mapper
// for POST. See ../SKILL.md section 3 for the full pattern.

/**
 * Parse a JSON-string column safely, returning a fallback when null/empty/invalid.
 * Used for: tags, params, inputFiles, outputFiles (Prisma stores as text).
 */
const safeParse = (s: string | null | undefined, fallback: unknown = []) => {
  if (s == null || s === '') return fallback
  try { return JSON.parse(s) } catch { return fallback }
}

/**
 * Convert a value that may be a string (already-JSON) OR an array to a JSON string
 * for writing back to Prisma's text column.
 */
const toJsonString = (v: unknown, fallback = '[]'): string => {
  if (typeof v === 'string') return v
  return v ? JSON.stringify(v) : fallback
}

/**
 * Map a Prisma script row to the frontend Script shape.
 * Adjust the field list to match your Prisma schema and frontend Script interface.
 */
export const normalizeScript = (s: any) => ({
  id: s.id,
  name: s.name,
  description: s.description ?? '',
  code: s.content ?? '',                 // <-- rename to match your frontend
  language: s.language ?? 'python',
  category: s.category ?? 'Uncategorized',
  filename: s.filename,
  source: s.source ?? 'manual',
  sourceUrl: s.sourceUrl ?? undefined,
  params: safeParse(s.params, []),
  inputFiles: safeParse(s.inputFiles, []),
  outputFiles: safeParse(s.outputFiles, []),
  tags: safeParse(s.tags, []),
  // Frontend-only fields that aren't in the DB (synthesize sensible defaults):
  isFavorite: false,
  isPinned: false,
  rating: s.rating ?? 0,
  version: 1,
  runCount: s._count?.executions ?? 0,
  createdAt: s.createdAt,
  updatedAt: s.updatedAt,
  externalApps: s.externalApps ?? [],
})

// Usage in a GET handler:
//   return NextResponse.json({ scripts: scripts.map(normalizeScript) })
//
// Usage in a POST handler (after db.script.create):
//   return NextResponse.json({ script: normalizeScript(script) }, { status: 201 })

// Inverse: accept either `content` or `code`, accept arrays or strings for
// multi-value fields, and write to Prisma's text columns.
export const denormalizeForCreate = (body: any) => {
  const { name, description, filename, content, code,
          category, language, source, sourceUrl,
          params, inputFiles, outputFiles, tags, rating } = body

  if (!name || !filename || (!content && !code)) {
    throw new Error('name, filename, and content/code are required')
  }

  return {
    name,
    description: description || '',
    filename,
    content: content || code,
    category: category || 'Uncategorized',
    language: language || 'python',
    source: source || 'manual',
    sourceUrl: sourceUrl || null,
    params: toJsonString(params),
    inputFiles: toJsonString(inputFiles),
    outputFiles: toJsonString(outputFiles),
    tags: toJsonString(tags),
    rating: rating || null,
  }
}

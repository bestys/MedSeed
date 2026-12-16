export function highlightSegments(text, errors) {
  const source = text || ''
  const sorted = (errors || [])
    .map((err, index) => ({
      ...err,
      index,
      start: Math.max(0, Number(err.start_offset) || 0),
      end: Math.max(0, Number(err.end_offset) || 0)
    }))
    .filter((err) => err.end > err.start)
    .sort((a, b) => a.start - b.start || a.end - b.end)

  const parts = []
  let cursor = 0
  for (const err of sorted) {
    const start = Math.max(err.start, cursor)
    const end = Math.min(source.length, err.end)
    if (end <= cursor) continue
    if (start > cursor) parts.push({ text: source.slice(cursor, start) })
    parts.push({ text: source.slice(start, end), error: err, index: err.index })
    cursor = end
  }
  if (cursor < source.length) parts.push({ text: source.slice(cursor) })
  if (!parts.length) parts.push({ text: source })
  return parts
}

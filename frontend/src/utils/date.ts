/**
 * Parse ISO datetime strings safely, treating timezone-naive backend timestamps as UTC
 * so browser rendering always converts accurately to the user's local timezone.
 */
export function parseUtcDate(value: string): Date {
  const trimmed = (value || "").trim();
  if (!trimmed) return new Date();
  const hasExplicitTz = /([zZ]|[+-]\d{2}:\d{2})$/.test(trimmed);
  const normalized = trimmed.includes("T") && !hasExplicitTz ? `${trimmed}Z` : trimmed;
  return new Date(normalized);
}

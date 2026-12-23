// Only mask summaries; the original address is still available in the management forms.
export function maskEmail(email: string): string {
  const at = email.lastIndexOf('@')
  if (at < 1) return ''
  return `${email.slice(0, Math.min(2, at))}***${email.slice(at)}`
}

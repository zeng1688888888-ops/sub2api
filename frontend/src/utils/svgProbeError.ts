import { extractApiErrorCode, extractApiErrorMessage } from './apiError'

export function svgProbeErrorMessage(error: unknown, t: (key: string) => string): string {
  const code = extractApiErrorCode(error)
  const status = (error as { status?: number } | null)?.status
  if (code === 'ECONNABORTED' || code === 'ETIMEDOUT' || status === 504 || status === 524) {
    return t('admin.accounts.svgProbe.requestTimeout')
  }
  if (code === 'ERR_NETWORK' || code === 'SVG_PROBE_INCOMPLETE_RESPONSE') {
    return t('admin.accounts.svgProbe.connectionInterrupted')
  }
  return extractApiErrorMessage(error, t('admin.accounts.svgProbe.failed'))
}

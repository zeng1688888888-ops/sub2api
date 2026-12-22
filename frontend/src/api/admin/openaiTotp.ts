import { apiClient } from '../client'

export interface TOTPExport {
  email: string
  password?: string
  secret: string
  otpauth_uri: string
  state: string
  source: 'current'
}

export async function exportTOTP(id: number, source: 'current', includePassword = false, signal?: AbortSignal): Promise<TOTPExport> {
  return (await apiClient.post(`/admin/accounts/${id}/totp-export`, {
    source,
    include_password: includePassword
  }, { signal })).data
}

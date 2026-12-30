import type { paths } from './schema'

const endpoint = '/api/v1/health'
type Health = paths[typeof endpoint]['get']['responses'][200]['content']['application/json']

export async function getHealth(): Promise<Health> {
  const response = await fetch(endpoint, { cache: 'no-store', signal: AbortSignal.timeout(5000) })
  if (!response.ok) throw new Error('服务不可用')
  const data: Health = await response.json()
  if (data?.status !== 'ok' || data.mode !== 'local' || typeof data.version !== 'string') {
    throw new Error('响应格式错误')
  }
  return data
}

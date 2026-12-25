
import type {
  Shipment,
  AgentMessageRequest,
  AgentMessageResponse,
} from '../types'

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/$/, '')

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(
      body?.detail || `Request failed (${response.status})`,
    )
  }

  return response.json() as Promise<T>
}

export function getShipment(
  brandSlug: string,
  awb: string,
): Promise<Shipment> {
  return request<Shipment>(
    `/api/v1/shipments/${encodeURIComponent(brandSlug)}/${encodeURIComponent(awb)}`,
  )
}

export function sendAgentMessage(
  payload: AgentMessageRequest,
): Promise<AgentMessageResponse> {
  return request<AgentMessageResponse>(
    '/api/v1/agent/message',
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  )
}

export type OpsDashboard = {
  metrics: {
    total_shipments: number
    total_ndrs: number
    successful_recoveries: number
    pending_recoveries: number
    failed_recoveries: number
  }
  recent_shipments: {
    awb: string
    customer_name: string
    status: string
    brand: string
    ndr_count: number
  }[]
}

export function getOpsDashboard(): Promise<OpsDashboard> {
  return request<OpsDashboard>('/api/v1/ops/dashboard')
}

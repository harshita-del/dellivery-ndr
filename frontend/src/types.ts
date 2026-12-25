
export interface NDRHistory {
  id: string
  external_event_id: string | null
  failure_reason: string
  attempt_number: number
  occurred_at: string
}

export interface Shipment {
  awb: string
  external_order_id: string | null
  customer_name: string | null
  customer_phone: string | null
  delivery_address: string | null
  pincode: string | null
  payment_mode: string
  cod_amount: string
  status: string
  ndr_events: NDRHistory[]
}

export interface AgentMessageRequest {
  brand_slug: string
  awb: string
  message: string
  channel: string
}

export interface AgentMessageResponse {
  conversation_id: string
  intent: string
  confidence: number
  decision: string
  response_message: string
  missing_fields: string[]
  requires_customer_confirmation: boolean
}

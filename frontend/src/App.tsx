
import { useState, useEffect, type FormEvent } from 'react'
import {
  Package, Truck, Send, Bot, User, ShieldCheck,
  MapPin, Clock, ArrowRight, RefreshCw, MessageCircle,
  LayoutDashboard, MessageSquare, TrendingUp, AlertCircle,
} from 'lucide-react'
import {
  getShipment,
  sendAgentMessage,
  getOpsDashboard,
} from './services/api'
import type { Shipment } from './types'
import type { OpsDashboard } from './services/api'
import './App.css'

import { useState, type FormEvent } from 'react'
import {
  Package, Truck, Send, Bot, User, ShieldCheck,
  MapPin, Clock, ArrowRight, RefreshCw, MessageCircle,
} from 'lucide-react'
import { getShipment, sendAgentMessage } from './services/api'
import type { Shipment } from './types'
import './App.css'

type ChatMessage = {
  sender: 'customer' | 'agent'
  content: string
  decision?: string
  confirmation?: boolean
}

function App() {
  const [brand, setBrand] = useState('plum')
  const [awb, setAwb] = useState('')
  const [shipment, setShipment] = useState<Shipment | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [lookingUp, setLookingUp] = useState(false)
  const [error, setError] = useState('')
  

  async function lookupShipment(e: FormEvent) {
    e.preventDefault()
    if (!brand.trim() || !awb.trim()) return

    setLookingUp(true)
    setError('')
    setShipment(null)
    setMessages([])
   

    try {
      const result = await getShipment(brand.trim(), awb.trim())
      setShipment(result)
      setMessages([{
        sender: 'agent',
        content: `Hi ${result.customer_name || 'there'}! Welcome to Dellivery. I can help you recover your delivery. What would you like to do?`,
      }])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to find shipment.')
    } finally {
      setLookingUp(false)
    }
  }

  async function sendMessage(text?: string) {
    const content = (text ?? message).trim()
    if (!content || !shipment || loading) return

    setMessage('')
    setError('')
    setMessages(prev => [...prev, { sender: 'customer', content }])
    setLoading(true)

    try {
      const result = await sendAgentMessage({
        brand_slug: brand.trim(),
        awb: shipment.awb,
        message: content,
        channel: 'web_chat',
      })

      
      setMessages(prev => [...prev, {
        sender: 'agent',
        content: result.response_message,
        decision: result.decision,
        confirmation: result.requires_customer_confirmation,
      }])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Message could not be sent.')
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    void sendMessage()
  }

  function resetChat() {
    setShipment(null)
    setMessages([])
    setAwb('')
    setError('')
    
  }

  const latestMessage = messages[messages.length - 1]
  const needsConfirmation =
    latestMessage?.sender === 'agent' &&
    latestMessage.confirmation === true

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/">
          <span className="brand-icon"><Package size={23} /></span>
          <span>Dellivery<span className="brand-dot">.</span></span>
        </a>
        <div className="topbar-right">
          <span className="secure-label"><ShieldCheck size={15} /> Secure delivery support</span>
          <span className="online-indicator">● Online</span>
        </div>
      </header>

      <section className="page-content">
        <div className="intro">
          <span className="eyebrow">DELIVERY RECOVERY, SIMPLIFIED</span>
          <h1>Your delivery.<br /><span>Back on track.</span></h1>
          <p>Missed a delivery? Our AI assistant is here to help you get your order back on its way.</p>
        </div>

        {!shipment ? (
          <section className="lookup-card">
            <div className="card-heading">
              <div className="heading-icon"><Truck size={22} /></div>
              <div>
                <h2>Find your shipment</h2>
                <p>Enter your shipment details to get started.</p>
              </div>
            </div>

            <form onSubmit={lookupShipment} className="lookup-form">
              <label>
                Brand
                <input
                  value={brand}
                  onChange={e => setBrand(e.target.value)}
                  placeholder="e.g. plum"
                  required
                />
              </label>
              <label>
                AWB / Tracking number
                <input
                  value={awb}
                  onChange={e => setAwb(e.target.value)}
                  placeholder="e.g. DLV0E65100001"
                  required
                />
              </label>
              {error && <p className="error-message">{error}</p>}
              <button className="primary-button" disabled={lookingUp}>
                {lookingUp ? 'Finding shipment...' : 'Find my delivery'}
                {!lookingUp && <ArrowRight size={17} />}
              </button>
            </form>
            <div className="privacy-note"><ShieldCheck size={15} /> Your shipment information stays protected.</div>
          </section>
        ) : (
          <div className="workspace">
            <section className="shipment-card">
              <div className="shipment-card-top">
                <div>
                  <span className="section-label">YOUR SHIPMENT</span>
                  <h2>{shipment.awb}</h2>
                </div>
                <span className="status-pill">{shipment.status.replaceAll('_', ' ')}</span>
              </div>

              <div className="shipment-details">
                <div className="detail-item">
                  <User size={17} />
                  <div><span>Customer</span><strong>{shipment.customer_name || 'Customer'}</strong></div>
                </div>
                <div className="detail-item">
                  <MapPin size={17} />
                  <div><span>Delivery address</span><strong>{shipment.delivery_address || 'Not available'}</strong></div>
                </div>
                <div className="detail-item">
                  <Package size={17} />
                  <div><span>Payment</span><strong>{shipment.payment_mode} {shipment.cod_amount ? `· ₹${shipment.cod_amount}` : ''}</strong></div>
                </div>
              </div>

              {shipment.ndr_events.length > 0 && (
                <div className="ndr-info">
                  <span className="section-label">LATEST DELIVERY ISSUE</span>
                  <strong>{shipment.ndr_events[shipment.ndr_events.length - 1].failure_reason}</strong>
                </div>
              )}
              <button className="text-button" onClick={resetChat}>
                <RefreshCw size={14} /> Track another shipment
              </button>
            </section>

            <section className="chat-card">
              <div className="chat-header">
                <div className="assistant-avatar"><Bot size={22} /></div>
                <div className="assistant-info">
                  <strong>Dellivery Assistant</strong>
                  <span><span className="green-dot" /> AI-powered delivery support</span>
                </div>
                <MessageCircle className="chat-header-icon" size={21} />
              </div>

              <div className="chat-messages">
                <div className="date-divider"><span>YOUR CONVERSATION</span></div>
                {messages.map((item, index) => (
                  <div
                    className={`message-row ${item.sender === 'customer' ? 'customer-row' : ''}`}
                    key={index}
                  >
                    {item.sender === 'agent' && <div className="message-avatar"><Bot size={16} /></div>}
                    <div className={`message-bubble ${item.sender}`}>
                      <p>{item.content}</p>
                      <span className="message-time">{item.sender === 'agent' ? 'Dellivery AI' : 'You'}</span>
                    </div>
                    {item.sender === 'customer' && <div className="message-avatar customer-avatar"><User size={16} /></div>}
                  </div>
                ))}

                {loading && (
                  <div className="message-row">
                    <div className="message-avatar"><Bot size={16} /></div>
                    <div className="message-bubble agent typing">Thinking<span>.</span><span>.</span><span>.</span></div>
                  </div>
                )}

                {error && <p className="error-message chat-error">{error}</p>}
              </div>

              {needsConfirmation && !loading && (
                <div className="confirmation-panel">
                  <div className="confirmation-title"><Clock size={17} /> Confirmation required</div>
                  <p>Please confirm the proposed delivery action to proceed.</p>
                  <button
                    className="confirm-button"
                    onClick={() => void sendMessage('Yes, confirm')}
                  >
                    Yes, confirm reattempt <ArrowRight size={16} />
                  </button>
                </div>
              )}

              <form className="chat-input-area" onSubmit={handleSubmit}>
                <input
                  value={message}
                  onChange={e => setMessage(e.target.value)}
                  placeholder="Type your message..."
                  disabled={loading}
                />
                <button type="submit" disabled={loading || !message.trim()} aria-label="Send message">
                  <Send size={18} />
                </button>
              </form>
              <div className="chat-footer">Powered by Dellivery AI · Your delivery recovery assistant</div>
            </section>
          </div>
        )}

        <footer className="page-footer">
          <span>DELLIVERY © 2026</span>
          <span>Making every delivery count.</span>
        </footer>
      </section>
    </main>
  )
}

export default App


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

type ChatMessage = {
  sender: 'customer' | 'agent'
  content: string
  decision?: string
  confirmation?: boolean
}

function App() {
  const [activeView, setActiveView] = useState<'customer' | 'ops'>('customer')

  const [dashboard, setDashboard] = useState<OpsDashboard | null>(null)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [dashboardError, setDashboardError] = useState('')

  const [brand, setBrand] = useState('plum')
  const [awb, setAwb] = useState('')
  const [shipment, setShipment] = useState<Shipment | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [showReattemptPicker, setShowReattemptPicker] = useState(false)
  const [reattemptDate, setReattemptDate] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [lookingUp, setLookingUp] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (activeView !== 'ops') return

    setDashboardLoading(true)
    setDashboardError('')

    getOpsDashboard()
      .then(setDashboard)
      .catch(err => {
        setDashboardError(
          err instanceof Error ? err.message : 'Unable to load dashboard.',
        )
      })
      .finally(() => setDashboardLoading(false))
  }, [activeView])

  async function refreshDashboard() {
    setDashboardLoading(true)
    setDashboardError('')

    try {
      const result = await getOpsDashboard()
      setDashboard(result)
    } catch (err) {
      setDashboardError(
        err instanceof Error ? err.message : 'Unable to load dashboard.',
      )
    } finally {
      setDashboardLoading(false)
    }
  }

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

        <nav className="topbar-right">
          <button
            className={`nav-tab ${activeView === 'customer' ? 'active' : ''}`}
            onClick={() => setActiveView('customer')}
          >
            <MessageSquare size={16} />
            Customer Support
          </button>

          <button
            className={`nav-tab ${activeView === 'ops' ? 'active' : ''}`}
            onClick={() => setActiveView('ops')}
          >
            <LayoutDashboard size={16} />
            Operations
          </button>

          <span className="online-indicator">● Online</span>
        </nav>
      </header>

      <section className="page-content">
        {activeView === 'ops' ? (
          <section className="ops-dashboard">
            <div className="ops-heading">
              <div>
                <span className="eyebrow">DELLIVERY CONTROL CENTER</span>
                <h1>Operations <span>Overview.</span></h1>
                <p>Monitor delivery exceptions and recovery performance.</p>
              </div>

              <button
                className="primary-button ops-refresh"
                onClick={() => void refreshDashboard()}
                disabled={dashboardLoading}
              >
                <RefreshCw size={16} />
                {dashboardLoading ? 'Refreshing...' : 'Refresh data'}
              </button>
            </div>

            {dashboardError && (
              <p className="error-message">{dashboardError}</p>
            )}

            {dashboardLoading && !dashboard ? (
              <div className="ops-loading">Loading operations data...</div>
            ) : dashboard ? (
              <>
                <div className="ops-metrics">
                  <div className="ops-metric-card">
                    <div className="ops-metric-icon"><Package size={20} /></div>
                    <span>Total shipments</span>
                    <strong>{dashboard.metrics.total_shipments.toLocaleString()}</strong>
                    <small>Shipments tracked</small>
                  </div>

                  <div className="ops-metric-card">
                    <div className="ops-metric-icon"><AlertCircle size={20} /></div>
                    <span>NDR events</span>
                    <strong>{dashboard.metrics.total_ndrs.toLocaleString()}</strong>
                    <small>Delivery exceptions recorded</small>
                  </div>

                  <div className="ops-metric-card">
                    <div className="ops-metric-icon"><TrendingUp size={20} /></div>
                    <span>Successful recoveries</span>
                    <strong>{dashboard.metrics.successful_recoveries.toLocaleString()}</strong>
                    <small>Recovery actions completed</small>
                  </div>

                  <div className="ops-metric-card">
                    <div className="ops-metric-icon"><Clock size={20} /></div>
                    <span>Pending recoveries</span>
                    <strong>{dashboard.metrics.pending_recoveries.toLocaleString()}</strong>
                    <small>Awaiting completion</small>
                  </div>

                  <div className="ops-metric-card">
                    <div className="ops-metric-icon"><AlertCircle size={20} /></div>
                    <span>Failed recoveries</span>
                    <strong>{dashboard.metrics.failed_recoveries.toLocaleString()}</strong>
                    <small>Actions requiring attention</small>
                  </div>
                </div>

                <section className="ops-table-card">
                  <div className="ops-table-heading">
                    <div>
                      <h2>Recent shipments</h2>
                      <p>Latest shipments recorded in the system.</p>
                    </div>
                    <span className="ops-count">
                      {dashboard.recent_shipments.length} records
                    </span>
                  </div>

                  {dashboard.recent_shipments.length === 0 ? (
                    <p className="ops-empty">No shipments found.</p>
                  ) : (
                    <div className="ops-table-wrapper">
                      <table className="ops-table">
                        <thead>
                          <tr>
                            <th>AWB / Tracking ID</th>
                            <th>Customer</th>
                            <th>Brand</th>
                            <th>Status</th>
                            <th>NDR events</th>
                          </tr>
                        </thead>
                        <tbody>
                          {dashboard.recent_shipments.map(item => (
                            <tr key={item.awb}>
                              <td className="ops-awb">{item.awb}</td>
                              <td>{item.customer_name || '—'}</td>
                              <td>{item.brand}</td>
                              <td>
                                <span className="status-pill">
                                  {item.status.replaceAll('_', ' ')}
                                </span>
                              </td>
                              <td>{item.ndr_count}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
              </>
            ) : !dashboardError ? (
              <div className="ops-loading">No dashboard data available.</div>
            ) : null}
          </section>
        ) : (
          <>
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

                <div className="privacy-note">
                  <ShieldCheck size={15} />
                  Your shipment information stays protected.
                </div>
              </section>
            ) : (
              <div className="workspace">
                <section className="shipment-card">
                  <div className="shipment-card-top">
                    <div>
                      <span className="section-label">YOUR SHIPMENT</span>
                      <h2>{shipment.awb}</h2>
                    </div>
                    <span className="status-pill">
                      {shipment.status.replaceAll('_', ' ')}
                    </span>
                  </div>

                  <div className="shipment-details">
                    <div className="detail-item">
                      <User size={17} />
                      <div>
                        <span>Customer</span>
                        <strong>{shipment.customer_name || 'Customer'}</strong>
                      </div>
                    </div>

                    <div className="detail-item">
                      <MapPin size={17} />
                      <div>
                        <span>Delivery address</span>
                        <strong>{shipment.delivery_address || 'Not available'}</strong>
                      </div>
                    </div>

                    <div className="detail-item">
                      <Package size={17} />
                      <div>
                        <span>Payment</span>
                        <strong>
                          {shipment.payment_mode}
                          {shipment.cod_amount ? ` · ₹${shipment.cod_amount}` : ''}
                        </strong>
                      </div>
                    </div>
                  </div>

                  <section className="shipment-timeline">
  <div className="timeline-heading">
    <div>
      <span className="section-label">DELIVERY ACTIVITY</span>
      <h3>Shipment history</h3>
    </div>
    <span className="timeline-count">
      {shipment.ndr_events.length} events
    </span>
  </div>

  {shipment.ndr_events.length > 0 ? (
    <ol className="timeline-list">
      {[...shipment.ndr_events]
        .sort(
          (a, b) =>
            new Date(b.occurred_at).getTime() -
            new Date(a.occurred_at).getTime()
        )
        .map(event => (
          <li className="timeline-item" key={event.id}>
            <span className="timeline-marker" />

            <div className="timeline-content">
              <strong>
                {event.failure_reason.replaceAll('_', ' ')}
              </strong>

              <span>
                Delivery attempt {event.attempt_number}
              </span>

              <time dateTime={event.occurred_at}>
                {Number.isNaN(Date.parse(event.occurred_at))
                  ? 'Time unavailable'
                  : new Date(event.occurred_at).toLocaleString()}
              </time>
            </div>
          </li>
        ))}
    </ol>
  ) : (
    <p className="timeline-empty">
      No delivery exception events have been recorded for this shipment.
    </p>
  )}
</section>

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
                    <div className="date-divider">
                      <span>YOUR CONVERSATION</span>
                    </div>

                    {messages.map((item, index) => (
                      <div
                        className={`message-row ${item.sender === 'customer' ? 'customer-row' : ''}`}
                        key={index}
                      >
                        {item.sender === 'agent' && (
                          <div className="message-avatar"><Bot size={16} /></div>
                        )}

                        <div className={`message-bubble ${item.sender}`}>
                          <p>{item.content}</p>
                          <span className="message-time">
                            {item.sender === 'agent' ? 'Dellivery AI' : 'You'}
                          </span>
                        </div>

                        {item.sender === 'customer' && (
                          <div className="message-avatar customer-avatar">
                            <User size={16} />
                          </div>
                        )}
                      </div>
                    ))}

                                        {showReattemptPicker && (
                      <div className="reattempt-picker">
                        <div className="confirmation-title">
                          <Clock size={18} />
                          Reschedule your delivery
                        </div>

                        <p>Select your preferred delivery date.</p>

                        <label htmlFor="reattempt-date">
                          Delivery date
                        </label>

                        <input
                          id="reattempt-date"
                          type="date"
                          value={reattemptDate}
                          min={new Date(
                            Date.now() - new Date().getTimezoneOffset() * 60000
                          ).toISOString().slice(0, 10)}
                          onChange={e => setReattemptDate(e.target.value)}
                        />

                        <span className="section-label">
                          PREFERRED TIME SLOT
                        </span>

                        <div className="selected-slot">
                          <Clock size={16} />
                          Afternoon
                          <ShieldCheck size={16} />
                        </div>

                        <button
                          type="button"
                          className="confirm-button"
                          disabled={!reattemptDate}
                          onClick={() => {
                            const selectedDate = reattemptDate
                            setShowReattemptPicker(false)
                            setReattemptDate('')
                            void sendMessage(
                              `Please schedule my delivery reattempt for ${selectedDate} in the afternoon.`
                            )
                          }}
                        >
                          Continue <ArrowRight size={16} />
                        </button>

                        <button
                          type="button"
                          className="scheduler-cancel"
                          onClick={() => {
                            setShowReattemptPicker(false)
                            setReattemptDate('')
                          }}
                        >
                          Cancel
                        </button>
                      </div>
                    )}

                                        {messages.length === 1 && !loading && (
                      <div className="quick-actions">
                        <p className="quick-actions-label">HOW CAN I HELP YOU?</p>

                        <div className="quick-actions-grid">
                          <button
                            type="button"
                            className="quick-action-button"
                            onClick={() => void sendMessage('Where is my order?')}
                          >
                            <Package size={17} />
                            <span>Track my order</span>
                            <ArrowRight size={14} />
                          </button>

                          <button
                            type="button"
                            className="quick-action-button"
                            onClick={() => void sendMessage('I want to reschedule my delivery')}
                          >
                            <Clock size={17} />
                            <span>Reschedule delivery</span>
                            <ArrowRight size={14} />
                          </button>

                          <button
                            type="button"
                            className="quick-action-button"
                            onClick={() => void sendMessage('I need to update my delivery address')}
                          >
                            <MapPin size={17} />
                            <span>Update address</span>
                            <ArrowRight size={14} />
                          </button>

                          <button
                            type="button"
                            className="quick-action-button"
                            onClick={() => void sendMessage('I want to speak to customer support')}
                          >
                            <MessageCircle size={17} />
                            <span>Talk to support</span>
                            <ArrowRight size={14} />
                          </button>
                        </div>
                      </div>
                    )}
                    {loading && (
                      <div className="message-row">
                        <div className="message-avatar"><Bot size={16} /></div>
                        <div className="message-bubble agent typing">
                          Thinking<span>.</span><span>.</span><span>.</span>
                        </div>
                      </div>
                    )}

                    {error && <p className="error-message chat-error">{error}</p>}
                  </div>

                  {needsConfirmation && !loading && (
  <div className="confirmation-panel">
    <div className="confirmation-title">
      <ShieldCheck size={18} />
      Review & confirm your request
    </div>

    <p>
      Please review the proposed action in the conversation above.
      Nothing will be processed until you confirm.
    </p>

    <button
      className="confirm-button"
      onClick={() => void sendMessage('Yes, confirm')}
    >
      Confirm request <ArrowRight size={16} />
    </button>

    <span className="confirmation-hint">
      Need to change something? Send a message to the assistant.
    </span>
  </div>
)}

                  <form className="chat-input-area" onSubmit={handleSubmit}>
                    <input
                      value={message}
                      onChange={e => setMessage(e.target.value)}
                      placeholder="Type your message..."
                      disabled={loading}
                    />
                    <button
                      type="submit"
                      disabled={loading || !message.trim()}
                      aria-label="Send message"
                    >
                      <Send size={18} />
                    </button>
                  </form>

                  <div className="chat-footer">
                    Powered by Dellivery AI · Your delivery recovery assistant
                  </div>
                </section>
              </div>
            )}
          </>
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

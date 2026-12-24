import React, { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { Zap, ShieldCheck, WifiOff, Copy, Check, StopCircle, AlertTriangle } from 'lucide-react';
import { apiPost } from '../api';

export default function UserPWA({ sockets, tiers, selectedSocketId, setSelectedSocketId, onRefresh, lastSettled }) {
  const [selectedTier, setSelectedTier] = useState(tiers[0]?.id || 'tier_phone');
  const [pendingOrder, setPendingOrder] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);

  const socket = sockets.find((s) => s.id === selectedSocketId) || sockets[0];
  const activeSession = socket?.active_session;
  const currentTier = tiers.find((t) => t.id === selectedTier) || tiers[0];

  const qrUrl = `${window.location.origin}/?socket=${socket?.id || 'WL-01'}`;

  async function handleStartOrder() {
    if (!socket || !currentTier) return;
    setError('');
    setLoading(true);
    try {
      const res = await apiPost('/api/payments/create-order', {
        socket_id: socket.id,
        tier_id: currentTier.id,
      });
      setPendingOrder(res);
    } catch (e) {
      setError(e.message || 'Could not create order');
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmUpi() {
    if (!pendingOrder) return;
    setError('');
    setLoading(true);
    try {
      await apiPost('/api/payments/verify', {
        socket_id: socket.id,
        tier_id: pendingOrder.tier.id,
        order_id: pendingOrder.order.order_id,
      });
      setPendingOrder(null);
      await onRefresh();
    } catch (e) {
      setError(e.message || 'Payment verification failed');
    } finally {
      setLoading(false);
    }
  }

  async function handleStopAndRefund() {
    if (!activeSession) return;
    setLoading(true);
    setError('');
    try {
      await apiPost(`/api/sessions/${activeSession.id}/stop`, {});
      await onRefresh();
    } catch (e) {
      setError(e.message || 'Stop failed');
    } finally {
      setLoading(false);
    }
  }

  function copyToken(token) {
    navigator.clipboard.writeText(token);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  const tierBg = {
    cyan: 'bg-wl-cyan',
    lime: 'bg-wl-lime',
    orange: 'bg-wl-orange text-white',
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 w-full">
      {/* Left Column: Hardware Node Card + Live OLED + QR */}
      <div className="xl:col-span-5 min-w-0 space-y-5">
        <div className="brutal-card p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <span className="bg-wl-lime border-2 border-wl-ink px-2.5 py-0.5 font-mono text-xs font-bold uppercase">
              01 • RETROFIT POWER NODE
            </span>
            <select
              value={socket?.id || ''}
              onChange={(e) => {
                setSelectedSocketId(e.target.value);
                setPendingOrder(null);
              }}
              className="border-2 border-wl-ink bg-white px-2.5 py-1 font-mono text-xs font-bold max-w-full focus:outline-none"
            >
              {sockets.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} — {s.name}
                </option>
              ))}
            </select>
          </div>

          <h2 className="font-display text-3xl font-black uppercase tracking-tight">
            {socket?.name || 'WATTLOCK NODE'}
          </h2>
          <p className="font-mono text-xs text-neutral-700 mb-4">{socket?.location}</p>

          {/* Simulated OLED Screen + QR Sticker matching Slide 1 */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center bg-white border-2 border-wl-ink p-4">
            {/* OLED Display */}
            <div className="bg-wl-ink text-white border-2 border-wl-ink p-3.5 font-mono text-xs space-y-1.5">
              <div className="flex items-center justify-between text-[10px] text-neutral-400 border-b border-neutral-700 pb-1">
                <span>OLED 128×64</span>
                <span>{socket?.id}</span>
              </div>
              {activeSession ? (
                <>
                  <div className="text-wl-lime font-bold">
                    LIVE: {socket.session_wh.toFixed(2)} Wh / ₹{activeSession.amount_used.toFixed(2)}
                  </div>
                  <div>LOAD: {socket.current_watts.toFixed(0)}W / {activeSession.max_watts}W</div>
                  <div className="flex items-center gap-1.5 text-wl-lime pt-1">
                    <span className="inline-block w-2 h-2 rounded-full bg-wl-lime animate-pulse" />
                    ACTIVE • RELAY ON
                  </div>
                </>
              ) : (
                <>
                  <div className="text-wl-cyan font-bold">STATUS: LOCKED</div>
                  <div>RELAY: OFF (0.0 W)</div>
                  <div className="text-neutral-300 pt-1">SCAN QR TO PAY UPI</div>
                </>
              )}
            </div>

            {/* QR Sticker */}
            <div className="flex flex-col items-center">
              <div className="bg-wl-lime border-2 border-wl-ink p-2.5 shadow-brutal-sm">
                <QRCodeSVG value={qrUrl} size={104} bgColor="#C8FF00" fgColor="#111111" />
              </div>
              <span className="mt-2 bg-wl-ink text-white font-mono text-[10px] font-bold px-2 py-0.5 uppercase">
                SCAN TO PAY UPI
              </span>
            </div>
          </div>

          {socket?.tamper_alert && (
            <div className="mt-4 bg-wl-orange text-white border-2 border-wl-ink p-3 flex items-center gap-2 font-mono text-xs font-bold">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              TAMPER ALERT ACTIVE: Back-plate switch triggered on {socket.id}!
            </div>
          )}
        </div>

        {/* Last Settlement / Auto-Refund Receipt */}
        {lastSettled && lastSettled.socket_id === socket?.id && (
          <div className="brutal-card p-4 bg-wl-lime">
            <div className="flex items-center justify-between border-b-2 border-wl-ink pb-2 mb-2">
              <span className="font-display text-xl font-black uppercase">
                SETTLEMENT & AUTO-REFUND RECEIPT
              </span>
              <span className="bg-wl-ink text-wl-lime font-mono text-[11px] font-bold px-2 py-0.5">
                {lastSettled.status}
              </span>
            </div>
            <div className="font-mono text-xs space-y-1">
              <div>SESSION: {lastSettled.id}</div>
              <div>DELIVERED: {lastSettled.wh_used} Wh (₹{lastSettled.amount_used.toFixed(2)})</div>
              <div className="font-bold text-sm">
                REFUNDED: ₹{lastSettled.amount_refunded.toFixed(2)}{' '}
                {lastSettled.refund_id ? `(${lastSettled.refund_id})` : ''}
              </div>
              <div className="text-[11px] pt-1">{lastSettled.end_reason}</div>
            </div>
          </div>
        )}
      </div>

      {/* Right Column: Payment Flow OR Active Session */}
      <div className="xl:col-span-7 min-w-0">
        {error && (
          <div className="mb-4 bg-wl-orange text-white border-2 border-wl-ink p-3 font-mono text-xs font-bold">
            ERROR: {error}
          </div>
        )}

        {activeSession ? (
          <div className="brutal-card p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="bg-wl-lime border-2 border-wl-ink px-3 py-1 font-mono text-xs font-bold uppercase">
                03 • LIVE METERING & FRAUD GUARD
              </span>
              <span className="font-mono text-xs font-bold bg-wl-ink text-white px-2.5 py-1">
                {activeSession.id}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="border-2 border-wl-ink bg-white p-3">
                <div className="font-mono text-[10px] text-neutral-600">LIVE LOAD</div>
                <div className="font-display text-3xl font-black">
                  {socket.current_watts.toFixed(0)}W
                </div>
                <div className="font-mono text-[10px]">MAX {activeSession.max_watts}W</div>
              </div>
              <div className="border-2 border-wl-ink bg-white p-3">
                <div className="font-mono text-[10px] text-neutral-600">ENERGY USED</div>
                <div className="font-display text-3xl font-black">
                  {socket.session_wh.toFixed(1)}
                </div>
                <div className="font-mono text-[10px]">OF {activeSession.max_wh} Wh</div>
              </div>
              <div className="border-2 border-wl-ink bg-wl-cyan p-3">
                <div className="font-mono text-[10px]">AMOUNT USED</div>
                <div className="font-display text-3xl font-black">
                  ₹{activeSession.amount_used.toFixed(2)}
                </div>
                <div className="font-mono text-[10px]">PAID ₹{activeSession.amount_paid}</div>
              </div>
              <div className="border-2 border-wl-ink bg-wl-lime p-3">
                <div className="font-mono text-[10px]">REFUNDABLE</div>
                <div className="font-display text-3xl font-black">
                  ₹{Math.max(0, activeSession.amount_paid - activeSession.amount_used).toFixed(2)}
                </div>
                <div className="font-mono text-[10px]">PRO-RATA</div>
              </div>
            </div>

            {/* Wattage-Tier Fraud Guard Bar */}
            <div>
              <div className="flex justify-between font-mono text-xs font-bold mb-1">
                <span>WATTAGE-TIER FRAUD GUARD ({activeSession.tier_name})</span>
                <span className={socket.current_watts > activeSession.max_watts ? 'text-wl-orange' : ''}>
                  {((socket.current_watts / activeSession.max_watts) * 100).toFixed(0)}%
                </span>
              </div>
              <div className="w-full h-5 border-2 border-wl-ink bg-white">
                <div
                  className={`h-full transition-all duration-300 ${
                    socket.current_watts > activeSession.max_watts ? 'bg-wl-orange' : 'bg-wl-lime'
                  }`}
                  style={{
                    width: `${Math.min(100, (socket.current_watts / activeSession.max_watts) * 100)}%`,
                  }}
                />
              </div>
              <p className="font-mono text-[11px] text-neutral-600 mt-1">
                Exceeding {activeSession.max_watts}W for 3 seconds triggers automatic relay cutoff & pro-rata refund.
              </p>
            </div>

            {/* Offline-First Signed HMAC Token */}
            <div className="border-2 border-wl-ink bg-wl-cyan/30 p-4">
              <div className="flex items-center justify-between mb-1.5">
                <span className="flex items-center gap-1.5 font-mono text-xs font-bold">
                  <WifiOff className="w-4 h-4" />
                  OFFLINE-FIRST SIGNED HMAC TOKEN
                </span>
                <button
                  onClick={() => copyToken(activeSession.offline_token)}
                  className="brutal-btn bg-white px-2.5 py-1 font-mono text-[11px] font-bold flex items-center gap-1"
                >
                  {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied ? 'COPIED' : 'COPY'}
                </button>
              </div>
              <div className="font-mono text-sm font-extrabold bg-white border-2 border-wl-ink px-3 py-2 break-all">
                {activeSession.offline_token}
              </div>
              <p className="font-mono text-[11px] text-neutral-700 mt-1.5">
                Wi-Fi down at the stand? Paste this HMAC-SHA256 token into the ESP32 Serial / local BLE bridge to unlock locally.
              </p>
            </div>

            <button
              onClick={handleStopAndRefund}
              disabled={loading}
              className="w-full brutal-btn bg-wl-orange text-white py-3.5 font-display text-2xl font-black uppercase flex items-center justify-center gap-2"
            >
              <StopCircle className="w-6 h-6" />
              {loading ? 'SETTLING...' : 'STOP EARLY & CLAIM PRO-RATA REFUND'}
            </button>
          </div>
        ) : (
          <div className="brutal-card p-6 space-y-5">
            <div className="flex items-center justify-between">
              <span className="bg-wl-cyan border-2 border-wl-ink px-3 py-1 font-mono text-xs font-bold uppercase">
                02 • SELECT PACK & PAY VIA UPI
              </span>
              <span className="font-mono text-xs font-bold">ZERO APP LOGIN</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {tiers.map((tier) => {
                const isSelected = selectedTier === tier.id;
                return (
                  <button
                    key={tier.id}
                    type="button"
                    onClick={() => {
                      setSelectedTier(tier.id);
                      setPendingOrder(null);
                    }}
                    className={`text-left border-2 border-wl-ink p-4 transition-all ${
                      isSelected
                        ? 'bg-white shadow-brutal -translate-y-0.5 ring-2 ring-wl-ink'
                        : 'bg-wl-bg hover:bg-white'
                    }`}
                  >
                    <span
                      className={`inline-block border-2 border-wl-ink px-2 py-0.5 font-mono text-[10px] font-bold mb-2 ${
                        tierBg[tier.color] || 'bg-wl-lime'
                      }`}
                    >
                      {tier.badge} • ≤{tier.max_watts}W
                    </span>
                    <div className="font-display text-2xl font-black uppercase leading-tight">
                      {tier.name}
                    </div>
                    <div className="font-display text-4xl font-black my-2">₹{tier.price_inr}</div>
                    <div className="font-mono text-[11px] font-bold mb-1">
                      UP TO {tier.max_wh} Wh
                    </div>
                    <p className="font-sans text-xs text-neutral-700">{tier.description}</p>
                  </button>
                );
              })}
            </div>

            {!pendingOrder ? (
              <button
                onClick={handleStartOrder}
                disabled={loading}
                className="w-full brutal-btn bg-wl-lime py-4 font-display text-2xl font-black uppercase flex items-center justify-center gap-2"
              >
                <Zap className="w-6 h-6" />
                {loading
                  ? 'CREATING UPI ORDER...'
                  : `PAY ₹${currentTier?.price_inr || 10} VIA UPI → UNLOCK ${socket?.id || 'WL-01'}`}
              </button>
            ) : (
              <div className="border-2 border-wl-ink bg-white p-5 space-y-4">
                <div className="flex items-center justify-between border-b-2 border-wl-ink pb-2">
                  <span className="font-display text-2xl font-black uppercase">
                    UPI TEST CHECKOUT ({pendingOrder.order.mode.toUpperCase()})
                  </span>
                  <span className="font-mono text-xs font-bold bg-wl-lime border border-wl-ink px-2 py-0.5">
                    ₹{pendingOrder.order.amount_inr}
                  </span>
                </div>
                <div className="font-mono text-xs space-y-1 text-neutral-700">
                  <div>ORDER ID: {pendingOrder.order.order_id}</div>
                  <div>SOCKET: {socket?.id} • LIMIT: {pendingOrder.tier.max_watts}W / {pendingOrder.tier.max_wh}Wh</div>
                </div>
                <div className="flex flex-col sm:flex-row gap-3">
                  <button
                    onClick={handleConfirmUpi}
                    disabled={loading}
                    className="flex-1 brutal-btn bg-wl-lime py-3 font-display text-xl font-black uppercase flex items-center justify-center gap-2"
                  >
                    <ShieldCheck className="w-5 h-5" />
                    {loading ? 'UNLOCKING RELAY...' : 'CONFIRM UPI PAYMENT & UNLOCK'}
                  </button>
                  <button
                    onClick={() => setPendingOrder(null)}
                    className="brutal-btn bg-wl-bg px-4 py-3 font-mono text-xs font-bold uppercase"
                  >
                    CANCEL
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

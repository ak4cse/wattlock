import React, { useState } from 'react';
import { Activity, AlertTriangle, ShieldAlert, ZapOff, Gauge, RefreshCw } from 'lucide-react';
import { apiPost } from '../api';

export default function OwnerDashboard({ sockets, ledger, alerts, onRefresh }) {
  const [busyId, setBusyId] = useState('');

  const totalRevenue = ledger.reduce((acc, s) => acc + (s.amount_used || 0), 0);
  const totalRefunded = ledger.reduce((acc, s) => acc + (s.amount_refunded || 0), 0);
  const activeCount = sockets.filter((s) => s.relay_on).length;
  const alertCount = alerts.length;

  async function simAction(socketId, payload) {
    setBusyId(socketId);
    try {
      await apiPost(`/api/sockets/${socketId}/simulate-telemetry`, payload);
      await onRefresh();
    } finally {
      setBusyId('');
    }
  }

  async function simOutage(socketId) {
    setBusyId(socketId);
    try {
      await apiPost(`/api/sockets/${socketId}/simulate-outage`, {});
      await onRefresh();
    } finally {
      setBusyId('');
    }
  }

  return (
    <div className="space-y-6">
      {/* KPI Strip matching Slide 3 */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="brutal-card p-4 bg-wl-lime">
          <div className="font-mono text-xs font-bold uppercase">NET EARNINGS</div>
          <div className="font-display text-4xl font-black mt-1">₹{totalRevenue.toFixed(2)}</div>
          <div className="font-mono text-[11px] mt-1">{ledger.length} total sessions</div>
        </div>
        <div className="brutal-card p-4 bg-wl-cyan">
          <div className="font-mono text-xs font-bold uppercase">ACTIVE NODES</div>
          <div className="font-display text-4xl font-black mt-1">
            {activeCount} / {sockets.length}
          </div>
          <div className="font-mono text-[11px] mt-1">Live MQTT telemetry</div>
        </div>
        <div className="brutal-card p-4 bg-white">
          <div className="font-mono text-xs font-bold uppercase">AUTO-REFUNDS</div>
          <div className="font-display text-4xl font-black mt-1">₹{totalRefunded.toFixed(2)}</div>
          <div className="font-mono text-[11px] mt-1">Pro-rata settled</div>
        </div>
        <div className="brutal-card p-4 bg-wl-orange text-white">
          <div className="font-mono text-xs font-bold uppercase">SECURITY ALERTS</div>
          <div className="font-display text-4xl font-black mt-1">{alertCount}</div>
          <div className="font-mono text-[11px] mt-1">Fraud trips & tamper</div>
        </div>
      </div>

      {/* Live Socket Nodes + Built-in Demo Simulator */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {sockets.map((sock) => {
          const active = sock.active_session;
          return (
            <div key={sock.id} className="brutal-card p-4 sm:p-5 space-y-4 min-w-0">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold bg-wl-ink text-white px-2 py-0.5">
                    {sock.id}
                  </span>
                  <h3 className="font-display text-2xl font-black uppercase mt-1">{sock.name}</h3>
                  <p className="font-mono text-xs text-neutral-600">{sock.location}</p>
                </div>
                <span
                  className={`border-2 border-wl-ink px-2.5 py-1 font-mono text-xs font-bold uppercase ${
                    sock.relay_on
                      ? 'bg-wl-lime'
                      : sock.status === 'TRIPPED'
                      ? 'bg-wl-orange text-white'
                      : 'bg-wl-bg'
                  }`}
                >
                  {sock.relay_on ? 'RELAY ON' : sock.status}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 font-mono text-xs">
                <div className="border-2 border-wl-ink bg-white p-2.5">
                  <div className="text-[10px] text-neutral-500">WATTS</div>
                  <div className="font-bold text-base">{sock.current_watts.toFixed(1)} W</div>
                </div>
                <div className="border-2 border-wl-ink bg-white p-2.5">
                  <div className="text-[10px] text-neutral-500">SESSION Wh</div>
                  <div className="font-bold text-base">{sock.session_wh.toFixed(2)} Wh</div>
                </div>
                <div className="border-2 border-wl-ink bg-white p-2.5">
                  <div className="text-[10px] text-neutral-500">TAMPER</div>
                  <div className={`font-bold text-base ${sock.tamper_alert ? 'text-wl-orange' : ''}`}>
                    {sock.tamper_alert ? 'ALERT!' : 'SEALED'}
                  </div>
                </div>
              </div>

              {/* Judge / Demo Quick Simulation Controls */}
              <div className="border-t-2 border-wl-ink pt-3">
                <div className="font-mono text-[11px] font-bold uppercase text-neutral-600 mb-2 flex items-center gap-1.5">
                  <Activity className="w-3.5 h-3.5" />
                  LIVE DEMO / WOKWI OVERRIDE CONTROLS
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={!active || busyId === sock.id}
                    onClick={() =>
                      simAction(sock.id, {
                        watts: 68.5,
                        wh: Number((sock.session_wh + 18.5).toFixed(2)),
                      })
                    }
                    className="brutal-btn bg-wl-lime px-2.5 py-1.5 font-mono text-[11px] font-bold disabled:opacity-40 flex items-center gap-1"
                  >
                    <Gauge className="w-3.5 h-3.5" /> +68W LOAD
                  </button>
                  <button
                    disabled={!active || busyId === sock.id}
                    onClick={() =>
                      simAction(sock.id, {
                        event: 'FRAUD_TRIP',
                        watts: 1480,
                        wh: sock.session_wh,
                      })
                    }
                    className="brutal-btn bg-wl-orange text-white px-2.5 py-1.5 font-mono text-[11px] font-bold disabled:opacity-40 flex items-center gap-1"
                  >
                    <ShieldAlert className="w-3.5 h-3.5" /> HEATER FRAUD (1480W)
                  </button>
                  <button
                    disabled={!active || busyId === sock.id}
                    onClick={() => simOutage(sock.id)}
                    className="brutal-btn bg-wl-cyan px-2.5 py-1.5 font-mono text-[11px] font-bold disabled:opacity-40 flex items-center gap-1"
                  >
                    <ZapOff className="w-3.5 h-3.5" /> GRID OUTAGE
                  </button>
                  <button
                    disabled={busyId === sock.id}
                    onClick={() =>
                      simAction(sock.id, {
                        event: sock.tamper_alert ? 'TAMPER_CLEARED' : 'TAMPER_ALERT',
                      })
                    }
                    className="brutal-btn bg-white px-2.5 py-1.5 font-mono text-[11px] font-bold flex items-center gap-1"
                  >
                    <AlertTriangle className="w-3.5 h-3.5" />
                    {sock.tamper_alert ? 'CLEAR TAMPER' : 'TRIGGER TAMPER'}
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Alerts + Settlement Ledger */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-5 min-w-0 brutal-card p-4 sm:p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-display text-2xl font-black uppercase">SECURITY & TRIP FEED</h3>
            <button onClick={onRefresh} className="brutal-btn bg-white p-1.5">
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
          <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
            {alerts.length === 0 ? (
              <div className="font-mono text-xs text-neutral-500 border-2 border-dashed border-neutral-400 p-4 text-center">
                No fraud or tamper alerts yet.
              </div>
            ) : (
              alerts.map((a) => (
                <div key={a.id} className="border-2 border-wl-ink bg-white p-2.5 font-mono text-xs">
                  <div className="flex justify-between font-bold mb-1">
                    <span className="bg-wl-orange text-white px-1.5 py-0.5 text-[10px]">
                      {a.alert_type}
                    </span>
                    <span>{a.socket_id}</span>
                  </div>
                  <div className="text-[11px]">{a.message}</div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="xl:col-span-7 min-w-0 brutal-card p-4 sm:p-5 overflow-x-auto">
          <h3 className="font-display text-2xl font-black uppercase mb-3">
            SETTLEMENT & PRO-RATA REFUND LEDGER
          </h3>
          <table className="w-full border-collapse font-mono text-xs">
            <thead>
              <tr className="bg-wl-ink text-white text-left">
                <th className="p-2 border border-wl-ink">SESSION</th>
                <th className="p-2 border border-wl-ink">NODE</th>
                <th className="p-2 border border-wl-ink">PAID</th>
                <th className="p-2 border border-wl-ink">USED</th>
                <th className="p-2 border border-wl-ink">REFUND</th>
                <th className="p-2 border border-wl-ink">STATUS</th>
              </tr>
            </thead>
            <tbody>
              {ledger.length === 0 ? (
                <tr>
                  <td colSpan="6" className="p-4 text-center border border-wl-ink text-neutral-500">
                    No sessions recorded yet. Start one in User PWA!
                  </td>
                </tr>
              ) : (
                ledger.map((s) => (
                  <tr key={s.id} className="bg-white">
                    <td className="p-2 border border-wl-ink font-bold">{s.id}</td>
                    <td className="p-2 border border-wl-ink">{s.socket_id}</td>
                    <td className="p-2 border border-wl-ink">₹{s.amount_paid.toFixed(2)}</td>
                    <td className="p-2 border border-wl-ink">₹{s.amount_used.toFixed(2)}</td>
                    <td className="p-2 border border-wl-ink font-bold">
                      ₹{s.amount_refunded.toFixed(2)}
                    </td>
                    <td className="p-2 border border-wl-ink">
                      <span
                        className={`px-1.5 py-0.5 text-[10px] font-bold border border-wl-ink ${
                          s.status === 'ACTIVE'
                            ? 'bg-wl-lime'
                            : s.status === 'FRAUD_TRIPPED'
                            ? 'bg-wl-orange text-white'
                            : 'bg-wl-cyan'
                        }`}
                      >
                        {s.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

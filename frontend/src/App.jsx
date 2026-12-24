import React, { useEffect, useState, useCallback } from 'react';
import { QrCode, LayoutDashboard, Radio } from 'lucide-react';
import { apiGet, getWsUrl } from './api';
import UserPWA from './components/UserPWA';
import OwnerDashboard from './components/OwnerDashboard';

export default function App() {
  const params = new URLSearchParams(window.location.search);
  const initialSocket = params.get('socket') || 'WL-01';

  const [tab, setTab] = useState('user');
  const [sockets, setSockets] = useState([]);
  const [tiers, setTiers] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [health, setHealth] = useState(null);
  const [selectedSocketId, setSelectedSocketId] = useState(initialSocket);
  const [lastSettled, setLastSettled] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [h, t, s, l, a] = await Promise.all([
        apiGet('/api/health'),
        apiGet('/api/tiers'),
        apiGet('/api/sockets'),
        apiGet('/api/ledger'),
        apiGet('/api/alerts'),
      ]);
      setHealth(h);
      setTiers(t);
      setSockets(s);
      setLedger(l);
      setAlerts(a);
    } catch (e) {
      console.error('Failed to load Wattlock state:', e);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    let ws;
    let timer;
    function connect() {
      ws = new WebSocket(getWsUrl());
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.socket) {
            setSockets((prev) =>
              prev.map((s) => (s.id === msg.socket.id ? msg.socket : s))
            );
          }
          if (msg.type === 'session_settled') {
            if (msg.session) setLastSettled(msg.session);
            loadAll();
          } else if (msg.type === 'session_started' || msg.type === 'alert') {
            loadAll();
          }
        } catch (err) {
          console.error(err);
        }
      };
      ws.onclose = () => {
        timer = setTimeout(connect, 2500);
      };
    }
    connect();
    return () => {
      clearTimeout(timer);
      if (ws) ws.close();
    };
  }, [loadAll]);

  return (
    <div className="min-h-screen w-full max-w-full overflow-x-hidden flex flex-col">
      {/* Top Neo-Brutalist Header matching Slide 1 */}
      <header className="border-b-[3px] border-wl-ink bg-wl-card w-full">
        <div className="max-w-6xl mx-auto px-3 sm:px-4 py-3 sm:py-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3 min-w-0">
            <h1 className="font-display text-3xl sm:text-5xl font-black tracking-tight uppercase leading-none">
              WATTLOCK
            </h1>
            <span className="bg-wl-orange text-white border-2 border-wl-ink px-2 py-0.5 font-mono text-[10px] sm:text-[11px] font-bold uppercase -rotate-1 shadow-brutal-sm">
              PAY-PER-USE IoT POWER NODE
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`border-2 border-wl-ink px-2 py-1 font-mono text-[10px] sm:text-[11px] font-bold flex items-center gap-1 ${
                health?.mqtt_connected ? 'bg-wl-lime' : 'bg-wl-cyan'
              }`}
            >
              <Radio className="w-3.5 h-3.5 shrink-0" />
              {health?.mqtt_connected ? 'MQTT LIVE' : 'API + SIM READY'}
            </span>

            <button
              onClick={() => setTab('user')}
              className={`brutal-btn px-2.5 sm:px-3.5 py-1.5 font-mono text-[11px] sm:text-xs font-bold uppercase flex items-center gap-1.5 ${
                tab === 'user' ? 'bg-wl-lime' : 'bg-white'
              }`}
            >
              <QrCode className="w-3.5 h-3.5 shrink-0" />
              USER PWA
            </button>

            <button
              onClick={() => setTab('owner')}
              className={`brutal-btn px-2.5 sm:px-3.5 py-1.5 font-mono text-[11px] sm:text-xs font-bold uppercase flex items-center gap-1.5 ${
                tab === 'owner' ? 'bg-wl-cyan' : 'bg-white'
              }`}
            >
              <LayoutDashboard className="w-3.5 h-3.5 shrink-0" />
              OWNER DASHBOARD
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6">
        {sockets.length === 0 ? (
          <div className="brutal-card p-8 text-center font-mono text-sm font-bold">
            CONNECTING TO WATTLOCK BACKEND...
          </div>
        ) : tab === 'user' ? (
          <UserPWA
            sockets={sockets}
            tiers={tiers}
            selectedSocketId={selectedSocketId}
            setSelectedSocketId={setSelectedSocketId}
            onRefresh={loadAll}
            lastSettled={lastSettled}
          />
        ) : (
          <OwnerDashboard
            sockets={sockets}
            ledger={ledger}
            alerts={alerts}
            onRefresh={loadAll}
          />
        )}
      </main>

      {/* Bottom Lime Strip matching Slide 5 */}
      <footer className="max-w-6xl w-full mx-auto px-4 pb-6">
        <div className="bg-wl-lime border-2 border-wl-ink shadow-brutal-sm py-2 px-4 text-center font-mono text-xs font-bold uppercase tracking-wide">
          NO APP LOGIN REQUIRED • PWA + QR DEEP LINK • OFFLINE HMAC TOKEN • PRO-RATA AUTO-REFUND
        </div>
      </footer>
    </div>
  );
}

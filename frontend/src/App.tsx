import { useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertCircle, ArrowDownRight, ArrowUpRight, Bell, Bookmark,
  ChartNoAxesCombined, ChevronDown, Clock3, Command, Compass, Database,
  Gamepad2, Gamepad, Gauge, LayoutDashboard, Plus, RefreshCw, Search,
  Settings, Sparkles, Tags, TrendingUp, Wifi, Zap
} from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getJson, postJson, type Game, type Summary } from './api'

type Health = { status: string; fortnite_api_configured: boolean }
const demoSeries = [
  { day: 'Mon', roblox: 42, fortnite: 28 }, { day: 'Tue', roblox: 47, fortnite: 31 },
  { day: 'Wed', roblox: 44, fortnite: 35 }, { day: 'Thu', roblox: 58, fortnite: 39 },
  { day: 'Fri', roblox: 63, fortnite: 37 }, { day: 'Sat', roblox: 72, fortnite: 45 },
  { day: 'Sun', roblox: 81, fortnite: 51 },
]
const nav = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Trend Radar', icon: TrendingUp, badge: 'NEW' },
  { label: 'Roblox Explorer', icon: Gamepad2 },
  { label: 'Fortnite Explorer', icon: Gamepad },
  { label: 'Cross-Platform', icon: Compass },
  { label: 'Mechanics & Genres', icon: Tags },
  { label: 'Watchlists', icon: Bookmark },
  { label: 'My Islands', icon: Gauge },
  { label: 'Alerts', icon: Bell },
]
function formatNumber(value?: number) {
  if (value === undefined || value === null) return '—'
  return new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 }).format(value)
}
function App() {
  const [page, setPage] = useState('Overview')
  const [summary, setSummary] = useState<Summary | null>(null)
  const [games, setGames] = useState<Game[]>([])
  const [health, setHealth] = useState<Health | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [search, setSearch] = useState('')
  const [platform, setPlatform] = useState('all')
  const [error, setError] = useState('')
  const [showAdd, setShowAdd] = useState(false)
  const [newGame, setNewGame] = useState({ platform: 'roblox', external_id: '', name: '' })

  async function load() {
    setError('')
    try {
      const [s, g, h] = await Promise.all([
        getJson<Summary>('/dashboard/summary'),
        getJson<Game[]>('/games?limit=100'),
        getJson<Health>('/health'),
      ])
      setSummary(s); setGames(g); setHealth(h)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not connect to backend')
    } finally { setLoading(false) }
  }
  useEffect(() => { void load(); const id = window.setInterval(() => void load(), 30000); return () => window.clearInterval(id) }, [])
  async function runCollection() {
    setBusy(true)
    try { await postJson('/collectors/run'); await load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Collection failed') }
    finally { setBusy(false) }
  }
  async function addGame(e: React.FormEvent) {
    e.preventDefault()
    try {
      await postJson('/games', newGame)
      setShowAdd(false); setNewGame({ platform: 'roblox', external_id: '', name: '' }); await load()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not add game') }
  }
  const filteredGames = useMemo(() => games.filter(g =>
    (platform === 'all' || g.platform === platform) &&
    `${g.name} ${g.external_id}`.toLowerCase().includes(search.toLowerCase())
  ), [games, platform, search])
  const activeLabel = page === 'Overview' ? 'Market overview' : page
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><ChartNoAxesCombined size={21}/></div><div><b>TrendScope</b><span>GAME INTELLIGENCE</span></div></div>
      <div className="workspace"><div className="workspace-icon">TS</div><div><b>Personal workspace</b><span>Local environment</span></div><ChevronDown size={15}/></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{nav.map(item => <button key={item.label} className={`nav-item ${page === item.label ? 'active' : ''}`} onClick={() => setPage(item.label)}><item.icon size={17}/><span>{item.label}</span>{item.badge && <em>{item.badge}</em>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="collector-card"><div className="collector-head"><span className="live-dot"/><b>Collectors</b><span className="live-text">LOCAL</span></div><div className="collector-row"><span>Roblox</span><span className="status-text">Ready</span></div><div className="collector-row"><span>Fortnite</span><span className={health?.fortnite_api_configured ? 'status-text' : 'muted'}>{health?.fortnite_api_configured ? 'Public API' : 'Unavailable'}</span></div></div>
        <button className="nav-item" onClick={() => setPage('Settings')}><Settings size={17}/>Settings</button>
        <div className="profile"><div className="avatar">D</div><div><b>Developer</b><span>Local instance</span></div><Command size={15}/></div>
      </div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <b>{activeLabel}</b></div><div className="top-actions"><div className="system-status"><span className="live-dot"/>{health?.status === 'ok' ? 'System operational' : 'Connecting'}</div><button className="icon-button" title="Alerts"><Bell size={17}/></button><div className="avatar small">D</div></div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow"><Sparkles size={13}/> MARKET INTELLIGENCE</div><h1>{page}</h1><p>{page === 'Overview' ? 'Your command center for discovering what players will want next.' : `Explore ${page.toLowerCase()} across Roblox and Fortnite.`}</p></div><div className="heading-actions"><button className="button secondary" onClick={() => setShowAdd(true)}><Plus size={16}/> Add game</button><button className="button primary" onClick={runCollection} disabled={busy}><RefreshCw size={16} className={busy ? 'spin' : ''}/>{busy ? 'Collecting…' : 'Refresh data'}</button></div></div>
        {error && <div className="error-banner"><AlertCircle size={16}/>{error}<button onClick={() => setError('')}>Dismiss</button></div>}
        {page === 'Overview' || page === 'Trend Radar' ? <>
          <div className="stats-grid">
            <Stat icon={<Gamepad2/>} label="Games monitored" value={formatNumber(summary?.total_games)} change="Across both platforms" tone="neutral"/>
            <Stat icon={<Activity/>} label="Roblox experiences" value={formatNumber(summary?.roblox_games)} change="Discovery network" tone="purple"/>
            <Stat icon={<Gamepad/>} label="Fortnite islands" value={formatNumber(summary?.fortnite_islands)} change="Island catalog" tone="blue"/>
            <Stat icon={<Bookmark/>} label="Watchlisted" value={formatNumber(summary?.watched_games)} change="Your tracked games" tone="green"/>
          </div>
          <div className="main-grid">
            <section className="panel chart-panel"><div className="panel-header"><div><h2>Platform activity index</h2><p>Sample visualization · live metrics will populate as history accumulates</p></div><button className="select-pill">Last 7 days <ChevronDown size={14}/></button></div><div className="chart-legend"><span><i className="legend-dot purple-dot"/> Roblox interest index</span><span><i className="legend-dot blue-dot"/> Fortnite interest index</span></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={demoSeries} margin={{ top: 12, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id="robloxFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#9b7cff" stopOpacity={0.24}/><stop offset="100%" stopColor="#9b7cff" stopOpacity={0}/></linearGradient><linearGradient id="fortniteFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#56a5ff" stopOpacity={0.18}/><stop offset="100%" stopColor="#56a5ff" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#20283a" vertical={false}/><XAxis dataKey="day" tick={{ fill: '#778197', fontSize: 11 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill: '#778197', fontSize: 11 }} axisLine={false} tickLine={false}/><Tooltip contentStyle={{ background: '#111827', border: '1px solid #29344a', borderRadius: 10, color: '#e8edf7' }}/><Area type="monotone" dataKey="roblox" stroke="#a78bfa" strokeWidth={2.5} fill="url(#robloxFill)"/><Area type="monotone" dataKey="fortnite" stroke="#60a5fa" strokeWidth={2.5} fill="url(#fortniteFill)"/></AreaChart></ResponsiveContainer></div><div className="chart-note"><AlertCircle size={14}/> Demo index values only. Real trend charts activate after enough snapshots have been collected.</div></section>
            <section className="panel radar-panel"><div className="panel-header"><div><h2>Trend radar</h2><p>Emerging opportunities</p></div><span className="coming-soon">BUILDING</span></div><div className="empty-state"><div className="empty-icon"><Zap size={22}/></div><b>Trend detection is warming up</b><p>Once the collectors build historical baselines, breakout detection will appear here.</p><div className="progress-track"><span/></div><small>Waiting for historical snapshots</small></div></section>
          </div>
        </> : <section className="panel explorer-panel"><div className="panel-header"><div><h2>Game library</h2><p>All discovered and manually tracked experiences</p></div><span className="count-pill">{filteredGames.length} games</span></div><div className="table-toolbar"><div className="search-box"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search games or IDs…"/></div><select value={platform} onChange={e => setPlatform(e.target.value)}><option value="all">All platforms</option><option value="roblox">Roblox</option><option value="fortnite">Fortnite</option></select></div><div className="table-wrap"><table><thead><tr><th>GAME</th><th>PLATFORM</th><th>EXTERNAL ID</th><th>LAST SEEN</th><th>STATUS</th><th></th></tr></thead><tbody>{filteredGames.map(g => <tr key={g.id}><td><div className="game-cell"><div className={`game-avatar ${g.platform}`}>{g.platform === 'roblox' ? <Gamepad2 size={16}/> : <Gamepad size={16}/>}</div><div><b>{g.name}</b><small>{g.creator_name || 'Creator unknown'}</small></div></div></td><td><span className={`platform-tag ${g.platform}`}>{g.platform}</span></td><td className="mono">{g.external_id}</td><td>{new Date(g.last_seen_at).toLocaleString()}</td><td><span className="status-chip"><span className="live-dot"/>{g.is_watched ? 'Watched' : 'Tracked'}</span></td><td><button className="text-button" onClick={async () => { await postJson(`/games/${g.id}/watch`); await load() }}>{g.is_watched ? 'Unwatch' : 'Watch'}</button></td></tr>)}{filteredGames.length === 0 && <tr><td colSpan={6}><div className="table-empty">{loading ? 'Loading games…' : 'No games yet. Add a Roblox universe ID or Fortnite island code to get started.'}</div></td></tr>}</tbody></table></div></section>}
        <div className="bottom-grid"><section className="panel compact-panel"><div className="panel-header"><div><h2>Recently tracked</h2><p>Latest additions to your library</p></div><button className="text-button" onClick={() => setPage('Roblox Explorer')}>View all <ArrowUpRight size={14}/></button></div>{summary?.latest_games?.length ? summary.latest_games.slice(0,4).map(g => <div className="recent-row" key={g.id}><div className={`game-avatar ${g.platform}`}>{g.platform === 'roblox' ? <Gamepad2 size={15}/> : <Gamepad size={15}/>}</div><div className="recent-name"><b>{g.name}</b><span>{g.platform}</span></div><span className="recent-time">{new Date(g.last_seen_at).toLocaleDateString()}</span></div>) : <div className="small-empty">Your tracked games will appear here.</div>}</section><section className="panel compact-panel"><div className="panel-header"><div><h2>Data collection</h2><p>Local pipeline status</p></div><Database size={17} className="muted-icon"/></div><div className="pipeline-row"><span><span className="live-dot"/> Database</span><b>Connected</b></div><div className="pipeline-row"><span><span className="live-dot"/> Roblox adapter</span><b>Ready for IDs</b></div><div className="pipeline-row"><span><span className={health?.fortnite_api_configured ? 'live-dot' : 'warning-dot'}/> Fortnite adapter</span><b>{health?.fortnite_api_configured ? 'Public API' : 'Unavailable'}</b></div><div className="pipeline-foot"><Clock3 size={13}/> Refresh interval configured in backend/.env</div></section></div>
        <footer>TrendScope <span>·</span> Local analytics workspace <span>·</span> Data stays on this PC</footer>
      </div>
    </main>
    {showAdd && <div className="modal-backdrop" onClick={() => setShowAdd(false)}><form className="modal" onSubmit={addGame} onClick={e => e.stopPropagation()}><div className="modal-head"><div><h2>Add a game</h2><p>Manually add an experience to your local library.</p></div><button type="button" className="icon-button" onClick={() => setShowAdd(false)}>×</button></div><label>Platform<select value={newGame.platform} onChange={e => setNewGame({...newGame, platform:e.target.value})}><option value="roblox">Roblox</option><option value="fortnite">Fortnite</option></select></label><label>{newGame.platform === 'roblox' ? 'Universe ID' : 'Island code'}<input required value={newGame.external_id} onChange={e => setNewGame({...newGame, external_id:e.target.value})} placeholder={newGame.platform === 'roblox' ? 'e.g. 123456789' : 'e.g. 1234-5678-9012'}/></label><label>Display name<input required value={newGame.name} onChange={e => setNewGame({...newGame, name:e.target.value})} placeholder="Game name"/></label><div className="modal-actions"><button type="button" className="button secondary" onClick={() => setShowAdd(false)}>Cancel</button><button className="button primary" type="submit">Add to library</button></div></form></div>}
  </div>
}
function Stat({ icon, label, value, change, tone }: { icon: React.ReactNode; label: string; value: string; change: string; tone: string }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><div className={`stat-icon ${tone}`}>{icon}</div></div><div className="stat-value">{value}</div><div className="stat-foot"><span className="neutral-bullet"/> {change}</div></div>
}
export default App

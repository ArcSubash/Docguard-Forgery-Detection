import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { adminAPI, providersAPI } from '../services/api'
import { Settings, Users, BarChart3, Plus, Trash2, Edit3, CheckCircle2, XCircle } from 'lucide-react'

export default function AdminPage() {
  const { user } = useAuth()
  const [stats, setStats] = useState(null)
  const [providers, setProviders] = useState([])
  const [users, setUsers] = useState([])
  const [tab, setTab] = useState('stats')
  const [loading, setLoading] = useState(true)
  const [newProvider, setNewProvider] = useState({ name: '', displayName: '', trustedDomains: '', providerClass: 'generic', active: true })
  const [adding, setAdding] = useState(false)
  const [addError, setAddError] = useState('')

  useEffect(() => {
    if (user?.role !== 'admin') return
    Promise.all([
      adminAPI.getStats(),
      providersAPI.list(),
      adminAPI.getUsers(),
    ]).then(([s, p, u]) => {
      setStats(s)
      setProviders(p.providers || [])
      setUsers(u.users || [])
    }).finally(() => setLoading(false))
  }, [user?.role])

  if (user?.role !== 'admin') {
    return (
      <div className="max-w-4xl mx-auto px-6 py-16 text-center">
        <XCircle size={40} className="text-red-400 mx-auto mb-4" />
        <p className="text-gray-700 font-medium">Admin access required.</p>
      </div>
    )
  }

  const handleAddProvider = async (e) => {
    e.preventDefault()
    setAddError('')
    if (!newProvider.name || !newProvider.displayName) { setAddError('Name and display name are required.'); return }
    setAdding(true)
    try {
      const domains = newProvider.trustedDomains.split(',').map(d => d.trim()).filter(Boolean)
      const result = await providersAPI.create({ ...newProvider, trustedDomains: domains })
      setProviders(p => [...p, result.provider])
      setNewProvider({ name: '', displayName: '', trustedDomains: '', providerClass: 'generic', active: true })
    } catch (err) {
      setAddError(err.response?.data?.error || 'Failed to create provider')
    } finally {
      setAdding(false)
    }
  }

  const toggleProvider = async (provider) => {
    try {
      const updated = await providersAPI.update(provider._id, { active: !provider.active })
      setProviders(ps => ps.map(p => p._id === provider._id ? updated.provider : p))
    } catch {}
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Admin Dashboard</h1>
        <p className="text-gray-500 text-sm mt-0.5">Manage providers, users, and system settings</p>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 p-1 bg-gray-100 rounded-lg w-fit mb-6">
        {[
          { id: 'stats', label: 'Statistics', icon: <BarChart3 size={14} /> },
          { id: 'providers', label: 'Providers', icon: <Settings size={14} /> },
          { id: 'users', label: 'Users', icon: <Users size={14} /> },
        ].map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-md text-sm font-medium transition-colors
              ${tab === t.id ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="text-center py-16 text-gray-400">Loading...</div>
      ) : tab === 'stats' ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: 'Total Users', value: stats?.totalUsers || 0 },
              { label: 'Total Documents', value: stats?.totalDocs || 0 },
              { label: 'Verified', value: stats?.verdictStats?.VERIFIED || 0 },
              { label: 'Possible Forgery', value: stats?.verdictStats?.POSSIBLE_FORGERY || 0 },
            ].map(s => (
              <div key={s.label} className="card p-5">
                <p className="text-2xl font-bold text-gray-900">{s.value}</p>
                <p className="text-xs text-gray-500 mt-0.5">{s.label}</p>
              </div>
            ))}
          </div>

          <div className="card p-6">
            <h2 className="section-title">Recent Audit Logs</h2>
            {stats?.recentLogs?.length > 0 ? (
              <div className="space-y-2">
                {stats.recentLogs.slice(0, 10).map(log => (
                  <div key={log._id} className="flex items-center gap-3 text-sm py-2 border-b border-gray-50">
                    <span className="text-xs text-gray-400 w-36 flex-shrink-0">{new Date(log.timestamp).toLocaleString()}</span>
                    <span className="font-mono text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">{log.action}</span>
                    <span className="text-gray-500 text-xs">{log.userId?.email || 'system'}</span>
                  </div>
                ))}
              </div>
            ) : <p className="text-sm text-gray-400">No recent logs</p>}
          </div>
        </div>
      ) : tab === 'providers' ? (
        <div className="space-y-6">
          {/* Add Provider */}
          <div className="card p-6">
            <h2 className="section-title">Add Verification Provider</h2>
            {addError && <div className="mb-3 text-sm text-red-600">{addError}</div>}
            <form onSubmit={handleAddProvider} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="form-label">Internal Name</label>
                <input className="form-input" placeholder="coursera" value={newProvider.name}
                  onChange={e => setNewProvider(p => ({ ...p, name: e.target.value }))} />
              </div>
              <div>
                <label className="form-label">Display Name</label>
                <input className="form-input" placeholder="Coursera" value={newProvider.displayName}
                  onChange={e => setNewProvider(p => ({ ...p, displayName: e.target.value }))} />
              </div>
              <div>
                <label className="form-label">Trusted Domains (comma-separated)</label>
                <input className="form-input" placeholder="coursera.org, www.coursera.org" value={newProvider.trustedDomains}
                  onChange={e => setNewProvider(p => ({ ...p, trustedDomains: e.target.value }))} />
              </div>
              <div>
                <label className="form-label">Provider Class</label>
                <select className="form-input" value={newProvider.providerClass}
                  onChange={e => setNewProvider(p => ({ ...p, providerClass: e.target.value }))}>
                  <option value="generic">Generic</option>
                  <option value="coursera">Coursera</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <button type="submit" disabled={adding} className="btn-primary">
                  <Plus size={15} />
                  {adding ? 'Adding...' : 'Add Provider'}
                </button>
              </div>
            </form>
          </div>

          {/* Provider list */}
          <div className="card overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-100">
              <h2 className="font-semibold text-gray-900 text-sm">Verification Providers</h2>
            </div>
            <div className="divide-y divide-gray-50">
              {providers.map(p => (
                <div key={p._id} className="px-6 py-4 flex items-center gap-4">
                  <div className="flex-1">
                    <p className="font-medium text-gray-900 text-sm">{p.displayName}</p>
                    <p className="text-xs text-gray-400 font-mono mt-0.5">{p.trustedDomains?.join(', ') || 'No domains configured'}</p>
                  </div>
                  <span className={`text-xs px-2 py-0.5 rounded font-medium ${p.providerClass === 'coursera' ? 'bg-blue-50 text-blue-700' : 'bg-gray-100 text-gray-600'}`}>
                    {p.providerClass}
                  </span>
                  <button
                    onClick={() => toggleProvider(p)}
                    className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border transition-colors ${
                      p.active ? 'bg-verified-50 text-verified-700 border-verified-200 hover:bg-verified-100' : 'bg-gray-100 text-gray-500 border-gray-200 hover:bg-gray-200'
                    }`}
                  >
                    {p.active ? <CheckCircle2 size={12} /> : <XCircle size={12} />}
                    {p.active ? 'Active' : 'Inactive'}
                  </button>
                </div>
              ))}
              {providers.length === 0 && <p className="px-6 py-4 text-sm text-gray-400">No providers configured.</p>}
            </div>
          </div>
        </div>
      ) : (
        /* Users tab */
        <div className="card overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-100">
            <h2 className="font-semibold text-gray-900 text-sm">Users ({users.length})</h2>
          </div>
          <div className="divide-y divide-gray-50">
            {users.map(u => (
              <div key={u._id} className="px-6 py-3 flex items-center gap-4 text-sm">
                <div className="flex-1">
                  <p className="font-medium text-gray-900">{u.name}</p>
                  <p className="text-xs text-gray-400">{u.email}</p>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded font-semibold ${u.role === 'admin' ? 'bg-brand-50 text-brand-700' : 'bg-gray-100 text-gray-600'}`}>
                  {u.role}
                </span>
                <span className="text-xs text-gray-400">{new Date(u.createdAt).toLocaleDateString()}</span>
              </div>
            ))}
            {users.length === 0 && <p className="px-6 py-4 text-sm text-gray-400">No users.</p>}
          </div>
        </div>
      )}
    </div>
  )
}

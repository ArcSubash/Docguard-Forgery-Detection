import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Upload, FileText, CheckCircle2, AlertTriangle, XCircle, HelpCircle, Info, Clock, ArrowRight } from 'lucide-react'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { documentsAPI } from '../services/api'
import { useAuth } from '../context/AuthContext'
import VerdictBadge from '../components/VerdictBadge'

const PIE_COLORS = { VERIFIED: '#22c55e', NEEDS_REVIEW: '#3b82f6', SUSPICIOUS: '#f59e0b', POSSIBLE_FORGERY: '#ef4444', UNABLE_TO_VERIFY: '#9ca3af' }

export default function DashboardPage() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    documentsAPI.list(1, 5).then(d => setData(d)).catch(e => setError('Failed to load documents')).finally(() => setLoading(false))
  }, [])

  const stats = data?.stats || {}
  const documents = data?.documents || []

  const pieData = [
    { name: 'Verified', value: stats.VERIFIED || 0, key: 'VERIFIED' },
    { name: 'Needs Review', value: stats.NEEDS_REVIEW || 0, key: 'NEEDS_REVIEW' },
    { name: 'Suspicious', value: stats.SUSPICIOUS || 0, key: 'SUSPICIOUS' },
    { name: 'Possible Forgery', value: stats.POSSIBLE_FORGERY || 0, key: 'POSSIBLE_FORGERY' },
    { name: 'Unable to Verify', value: stats.UNABLE_TO_VERIFY || 0, key: 'UNABLE_TO_VERIFY' },
  ].filter(d => d.value > 0)

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-500 text-sm mt-0.5">Welcome back, {user?.name}</p>
        </div>
        <Link to="/upload" className="btn-primary">
          <Upload size={16} />
          Verify Document
        </Link>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4 mb-8">
        <StatCard label="Total Analyzed" value={stats.total || 0} icon={<FileText size={20} className="text-brand-600" />} />
        <StatCard label="Verified" value={stats.VERIFIED || 0} icon={<CheckCircle2 size={20} className="text-verified-600" />} color="verified" />
        <StatCard label="Needs Review" value={stats.NEEDS_REVIEW || 0} icon={<Info size={20} className="text-blue-500" />} />
        <StatCard label="Suspicious" value={stats.SUSPICIOUS || 0} icon={<AlertTriangle size={20} className="text-suspicious-600" />} color="suspicious" />
        <StatCard label="Possible Forgery" value={stats.POSSIBLE_FORGERY || 0} icon={<XCircle size={20} className="text-forgery-600" />} color="forgery" />
        <StatCard label="Unable to Verify" value={stats.UNABLE_TO_VERIFY || 0} icon={<HelpCircle size={20} className="text-gray-500" />} />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Chart */}
        <div className="card p-6 lg:col-span-1">
          <h2 className="section-title">Results Distribution</h2>
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie data={pieData} cx="50%" cy="50%" innerRadius={55} outerRadius={80} paddingAngle={3} dataKey="value">
                  {pieData.map((entry) => (
                    <Cell key={entry.key} fill={PIE_COLORS[entry.key]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
                <Legend iconType="circle" iconSize={10} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-400 text-sm">
              No analyses yet
            </div>
          )}
        </div>

        {/* Recent Documents */}
        <div className="card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="section-title mb-0">Recent Analyses</h2>
            <Link to="/upload" className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1">
              New <ArrowRight size={12} />
            </Link>
          </div>

          {loading ? (
            <div className="space-y-3">
              {[1,2,3].map(i => <div key={i} className="h-14 bg-gray-100 rounded-lg animate-pulse" />)}
            </div>
          ) : error ? (
            <div className="text-sm text-red-600">{error}</div>
          ) : documents.length === 0 ? (
            <div className="text-center py-10">
              <FileText size={32} className="text-gray-300 mx-auto mb-3" />
              <p className="text-sm text-gray-500">No documents analyzed yet.</p>
              <Link to="/upload" className="btn-primary mt-4 text-sm py-2">
                <Upload size={14} /> Upload your first document
              </Link>
            </div>
          ) : (
            <div className="space-y-2">
              {documents.map(doc => (
                <Link
                  key={doc._id}
                  to={`/results/${doc._id}`}
                  className="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors group"
                >
                  <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center flex-shrink-0">
                    <FileText size={16} className="text-gray-500" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-900 truncate">{doc.originalName}</p>
                    <p className="text-xs text-gray-400">{new Date(doc.uploadDate).toLocaleDateString()}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {doc.verdict ? (
                      <VerdictBadge verdict={doc.verdict} />
                    ) : doc.status === 'processing' ? (
                      <span className="badge-unverified gap-1">
                        <Clock size={12} className="animate-pulse" /> Processing
                      </span>
                    ) : (
                      <span className="badge-unverified">Pending</span>
                    )}
                    <ArrowRight size={14} className="text-gray-300 group-hover:text-gray-500 transition-colors" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function StatCard({ label, value, icon, color }) {
  const bg = { verified: 'bg-verified-50', suspicious: 'bg-suspicious-50', forgery: 'bg-forgery-50' }
  return (
    <div className={`card p-5 ${color ? bg[color] : ''}`}>
      <div className="flex items-start justify-between mb-3">
        {icon}
      </div>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
      <p className="text-xs text-gray-500 font-medium mt-0.5">{label}</p>
    </div>
  )
}

import { CheckCircle2, XCircle, AlertTriangle, HelpCircle, Info } from 'lucide-react'

const VERDICTS = {
  VERIFIED: {
    label: 'Verified',
    className: 'badge-verified',
    icon: <CheckCircle2 size={14} />,
    bg: 'bg-verified-50 border-verified-500/30',
    text: 'text-verified-700',
  },
  NEEDS_REVIEW: {
    label: 'Needs Review',
    className: 'badge-needs-review',
    icon: <Info size={14} />,
    bg: 'bg-blue-50 border-blue-300',
    text: 'text-blue-700',
  },
  SUSPICIOUS: {
    label: 'Suspicious',
    className: 'badge-suspicious',
    icon: <AlertTriangle size={14} />,
    bg: 'bg-suspicious-50 border-suspicious-500/30',
    text: 'text-suspicious-700',
  },
  POSSIBLE_FORGERY: {
    label: 'Possible Forgery',
    className: 'badge-forgery',
    icon: <XCircle size={14} />,
    bg: 'bg-forgery-50 border-forgery-500/30',
    text: 'text-forgery-700',
  },
  UNABLE_TO_VERIFY: {
    label: 'Unable to Verify',
    className: 'badge-unverified',
    icon: <HelpCircle size={14} />,
    bg: 'bg-gray-100 border-gray-200',
    text: 'text-gray-600',
  },
}

export function VerdictBadge({ verdict, size = 'sm' }) {
  const config = VERDICTS[verdict] || VERDICTS.UNABLE_TO_VERIFY
  return (
    <span className={`inline-flex items-center gap-1.5 font-semibold border rounded-full
      ${config.bg} ${config.text}
      ${size === 'lg' ? 'px-4 py-1.5 text-base' : 'px-3 py-1 text-sm'}
    `}>
      {config.icon}
      {config.label}
    </span>
  )
}

export function VerdictHero({ verdict, riskScore }) {
  const config = VERDICTS[verdict] || VERDICTS.UNABLE_TO_VERIFY

  const colors = {
    VERIFIED: 'border-verified-500 bg-verified-50',
    NEEDS_REVIEW: 'border-blue-400 bg-blue-50',
    SUSPICIOUS: 'border-suspicious-500 bg-suspicious-50',
    POSSIBLE_FORGERY: 'border-forgery-500 bg-forgery-50',
    UNABLE_TO_VERIFY: 'border-gray-300 bg-gray-50',
  }

  const scoreColors = {
    VERIFIED: 'text-verified-700',
    NEEDS_REVIEW: 'text-blue-700',
    SUSPICIOUS: 'text-suspicious-700',
    POSSIBLE_FORGERY: 'text-forgery-700',
    UNABLE_TO_VERIFY: 'text-gray-600',
  }

  return (
    <div className={`rounded-xl border-2 p-6 ${colors[verdict] || colors.UNABLE_TO_VERIFY}`}>
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-2">
            Verification Result
          </p>
          <div className={`flex items-center gap-3 ${config.text}`}>
            <span className="text-2xl">{verdict === 'VERIFIED' ? '🟢' : verdict === 'NEEDS_REVIEW' ? '🔵' : verdict === 'SUSPICIOUS' ? '🟡' : verdict === 'POSSIBLE_FORGERY' ? '🔴' : '⚪'}</span>
            <h2 className="text-2xl font-bold">{config.label.toUpperCase()}</h2>
          </div>
        </div>
        {riskScore !== null && riskScore !== undefined && (
          <div className="text-right">
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-1">Risk Score</p>
            <p className={`text-4xl font-bold ${scoreColors[verdict]}`}>
              {riskScore}<span className="text-lg text-gray-400 font-normal"> / 100</span>
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

export default VerdictBadge

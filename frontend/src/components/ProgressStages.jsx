import { CheckCircle2, XCircle, AlertCircle, Clock, Loader2 } from 'lucide-react'

const STAGES = [
  { key: 'fileValidated', label: 'File validated' },
  { key: 'qrDetected', label: 'QR code scanned' },
  { key: 'urlAnalyzed', label: 'Verification URL analyzed' },
  { key: 'officialPageRetrieved', label: 'Official page retrieved' },
  { key: 'ocrCompleted', label: 'OCR text extraction' },
  { key: 'dataCompared', label: 'Data comparison' },
  { key: 'forensicsCompleted', label: 'Image forensics' },
  { key: 'riskCalculated', label: 'Risk score calculated' },
]

export default function ProgressStages({ stages = {}, isRunning = false, currentStage = null }) {
  const completedCount = Object.values(stages).filter(Boolean).length

  return (
    <div className="space-y-2">
      {STAGES.map((stage, index) => {
        const done = stages[stage.key]
        const isCurrent = isRunning && !done && index === completedCount

        return (
          <div
            key={stage.key}
            className={`flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-300
              ${done ? 'bg-verified-50' : isCurrent ? 'bg-brand-50' : 'bg-gray-50'}
            `}
          >
            <div className="flex-shrink-0">
              {done ? (
                <CheckCircle2 size={18} className="text-verified-600" />
              ) : isCurrent ? (
                <Loader2 size={18} className="text-brand-600 animate-spin" />
              ) : (
                <div className="w-4.5 h-4.5 rounded-full border-2 border-gray-300" style={{ width: 18, height: 18 }} />
              )}
            </div>
            <span className={`text-sm font-medium ${
              done ? 'text-verified-700' : isCurrent ? 'text-brand-700' : 'text-gray-400'
            }`}>
              {stage.label}
            </span>
            {done && <CheckCircle2 size={14} className="ml-auto text-verified-500 opacity-60" />}
          </div>
        )
      })}

      {/* Progress bar */}
      <div className="mt-4">
        <div className="flex justify-between text-xs text-gray-500 mb-1.5">
          <span>Progress</span>
          <span>{completedCount} / {STAGES.length} stages</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-1.5">
          <div
            className="bg-brand-600 h-1.5 rounded-full transition-all duration-500"
            style={{ width: `${(completedCount / STAGES.length) * 100}%` }}
          />
        </div>
      </div>
    </div>
  )
}

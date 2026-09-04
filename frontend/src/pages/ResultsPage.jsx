import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  QrCode, Globe, ScanLine, Shield, FileSearch, AlertTriangle,
  CheckCircle2, XCircle, ArrowLeft, Download, RefreshCw, Info,
  ExternalLink, ChevronDown, ChevronRight
} from 'lucide-react'
import { analysisAPI, reportsAPI } from '../services/api'
import { VerdictHero, VerdictBadge } from '../components/VerdictBadge'
import ComparisonTable from '../components/ComparisonTable'

export default function ResultsPage() {
  const { documentId } = useParams()
  const [data, setData] = useState(null)
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showAnnotated, setShowAnnotated] = useState(false)
  const [downloadingReport, setDownloadingReport] = useState(false)

  useEffect(() => {
    Promise.all([
      analysisAPI.get(documentId),
      reportsAPI.get(documentId).catch(() => null),
    ]).then(([analysisData, reportData]) => {
      setData(analysisData)
      setReport(reportData?.report)
    }).catch(e => {
      setError(e.response?.data?.error || 'Failed to load results')
    }).finally(() => setLoading(false))
  }, [documentId])

  const downloadReport = () => {
    if (!report) return
    setDownloadingReport(true)
    try {
      const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `docguard-report-${documentId}.json`
      a.click()
      URL.revokeObjectURL(url)
    } finally {
      setDownloadingReport(false)
    }
  }

  if (loading) return (
    <div className="max-w-4xl mx-auto px-6 py-16 text-center">
      <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
      <p className="text-gray-500 text-sm">Loading analysis results...</p>
    </div>
  )

  if (error) return (
    <div className="max-w-4xl mx-auto px-6 py-16 text-center">
      <XCircle size={40} className="text-red-400 mx-auto mb-4" />
      <p className="text-gray-700 font-medium mb-2">Unable to load results</p>
      <p className="text-gray-500 text-sm mb-5">{error}</p>
      <Link to="/dashboard" className="btn-secondary">← Back to dashboard</Link>
    </div>
  )

  const { analysis, document: doc } = data || {}
  if (!analysis) return null

  const qr = analysis.qrAnalysis || {}
  const url = analysis.urlAnalysis || {}
  const official = analysis.officialData || {}
  const ocr = analysis.ocrResults || {}
  const comparison = analysis.comparisonResults || {}
  const forensics = analysis.forensicResults || {}
  const metadata = analysis.metadataResults || {}
  const evidence = analysis.evidence || []

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-10 animate-fade-in">
      {/* Back + Actions */}
      <div className="flex items-center justify-between mb-6">
        <Link to="/dashboard" className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 transition-colors">
          <ArrowLeft size={16} /> Dashboard
        </Link>
        <div className="flex gap-2">
          <button onClick={downloadReport} disabled={!report || downloadingReport} className="btn-secondary text-sm py-2">
            <Download size={14} />
            {downloadingReport ? 'Downloading...' : 'Download Report'}
          </button>
          <Link to="/upload" className="btn-primary text-sm py-2">
            <RefreshCw size={14} />
            Verify Another
          </Link>
        </div>
      </div>

      {/* Document info */}
      <div className="text-sm text-gray-500 mb-4 flex items-center gap-2">
        <span className="font-medium text-gray-700">{doc?.originalName}</span>
        <span>·</span>
        <span>{new Date(analysis.createdAt).toLocaleString()}</span>
      </div>

      {/* Verdict Hero */}
      <div className="mb-6">
        <VerdictHero verdict={analysis.verdict} riskScore={analysis.riskScore} />
      </div>

      {/* Disclaimer */}
      <div className="mb-6 p-3.5 bg-amber-50 border border-amber-200 rounded-lg flex items-start gap-2.5 text-xs text-amber-800">
        <Info size={14} className="flex-shrink-0 mt-0.5" />
        This system performs automated forensic screening. A "Verified" result does not constitute legal proof.
        High-risk documents should be manually verified with the issuing organization.
      </div>

      <div className="space-y-6">
        {/* QR & URL Analysis */}
        <Section title="QR Verification" icon={<QrCode size={16} />}>
          <div className="grid grid-cols-2 gap-3">
            <InfoRow label="QR Code" value={qr.detected ? '✓ Detected' : '✗ Not detected'} ok={qr.detected} />
            {qr.url && <InfoRow label="Decoded URL" value={<span className="mono truncate max-w-xs block">{qr.url}</span>} />}
            <InfoRow label="HTTPS" value={url.https ? '✓ Valid' : url.https === false ? '✗ Not HTTPS' : '—'} ok={url.https} />
            <InfoRow label="Trusted Domain" value={url.trustedDomain ? `✓ ${url.registeredDomain || url.providerName}` : url.trustedDomain === false ? '✗ Not in registry' : '—'} ok={url.trustedDomain} />
            <InfoRow label="Redirect Count" value={url.redirectCount ?? '—'} />
            <InfoRow label="Final Domain" value={url.finalDomain || '—'} />
            {url.error && <div className="col-span-2 text-xs text-amber-700 bg-amber-50 p-2.5 rounded">{url.error}</div>}
          </div>

          {/* Redirect chain */}
          {url.redirectChain?.length > 0 && (
            <div className="mt-4">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Redirect Chain</p>
              <div className="space-y-1">
                {url.redirectChain.map((hop, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <span className="text-gray-400 w-4 text-right">{i + 1}</span>
                    <ChevronRight size={12} className="text-gray-300" />
                    <span className={`font-mono truncate ${hop.status >= 300 && hop.status < 400 ? 'text-brand-600' : 'text-gray-700'}`}>
                      {hop.url}
                    </span>
                    <span className="text-gray-400 flex-shrink-0">{hop.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Section>

        {/* Official Data */}
        <Section title="Official Verification Data" icon={<Globe size={16} />}>
          {official.retrieved ? (
            <div className="grid grid-cols-2 gap-3">
              <InfoRow label="Name" value={official.name || '—'} />
              <InfoRow label="Certificate ID" value={<span className="mono">{official.certificateId || '—'}</span>} />
              <InfoRow label="Course" value={official.course || '—'} />
              <InfoRow label="Issue Date" value={official.issueDate || '—'} />
              <InfoRow label="Institution" value={official.institution || '—'} />
              <InfoRow label="Status" value={official.status || 'Retrieved'} ok />
            </div>
          ) : (
            <div className="text-sm text-gray-500 py-2">
              {official.error || 'Official verification page could not be accessed.'}
            </div>
          )}
        </Section>

        {/* Field Comparison */}
        <Section title="Identity Verification" icon={<ScanLine size={16} />}>
          {Object.keys(comparison).length > 0 ? (
            <ComparisonTable comparison={comparison} />
          ) : (
            <p className="text-sm text-gray-500">Comparison not available — requires both OCR and official data.</p>
          )}
        </Section>

        {/* OCR Results */}
        <Section title="OCR Extraction" icon={<FileSearch size={16} />} collapsible>
          {ocr.success ? (
            <div>
              <div className="grid grid-cols-2 gap-3 mb-4">
                <InfoRow label="Name (extracted)" value={ocr.fields?.name || '—'} />
                <InfoRow label="Certificate ID" value={<span className="mono">{ocr.fields?.certificateId || '—'}</span>} />
                <InfoRow label="Course" value={ocr.fields?.course || '—'} />
                <InfoRow label="Date" value={ocr.fields?.issueDate || '—'} />
              </div>
              {ocr.rawText && (
                <div>
                  <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Raw Text</p>
                  <pre className="text-xs bg-gray-50 border border-gray-100 rounded p-3 overflow-auto max-h-36 text-gray-600 font-mono whitespace-pre-wrap">
                    {ocr.rawText.substring(0, 800)}{ocr.rawText.length > 800 ? '...' : ''}
                  </pre>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-gray-500">{ocr.error || 'OCR was not performed or failed.'}</p>
          )}
        </Section>

        {/* Forensic Analysis */}
        <Section title="Forensic Analysis" icon={<Shield size={16} />}>
          <div className="grid grid-cols-3 gap-3 mb-4">
            <ForensicCard label="ELA Score" value={forensics.elaScore != null ? forensics.elaScore.toFixed(1) : '—'}
              warning={forensics.elaScore > 15} />
            <ForensicCard label="Noise Score" value={forensics.noiseScore != null ? forensics.noiseScore.toFixed(3) : '—'}
              warning={forensics.noiseScore > 2} />
            <ForensicCard label="Image Suspicion"
              value={forensics.overallSuspicion || '—'}
              warning={forensics.overallSuspicion === 'HIGH' || forensics.overallSuspicion === 'MEDIUM'}
              ok={forensics.overallSuspicion === 'LOW'}
            />
          </div>

          {forensics.manipulationIndicators?.length > 0 && (
            <div className="mb-4">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Indicators</p>
              <ul className="space-y-1">
                {forensics.manipulationIndicators.map((ind, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-amber-700">
                    <AlertTriangle size={13} className="flex-shrink-0 mt-0.5" />
                    {ind}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {forensics.suspiciousRegions?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">
                Suspicious Regions ({forensics.suspiciousRegions.length})
              </p>
              <div className="space-y-1.5">
                {forensics.suspiciousRegions.slice(0, 5).map((r, i) => (
                  <div key={i} className={`text-xs p-2.5 rounded border ${r.severity === 'HIGH' ? 'bg-forgery-50 border-forgery-200 text-forgery-700' : 'bg-amber-50 border-amber-200 text-amber-700'}`}>
                    <span className="font-mono">({r.x},{r.y}) {r.w}×{r.h}px</span> — {r.reason}
                  </div>
                ))}
              </div>

              {forensics.annotatedImageBase64 && (
                <div className="mt-4">
                  <button
                    onClick={() => setShowAnnotated(s => !s)}
                    className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1"
                  >
                    {showAnnotated ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                    {showAnnotated ? 'Hide' : 'View'} Suspicious Regions Overlay
                  </button>
                  {showAnnotated && (
                    <div className="mt-3 rounded-lg overflow-hidden border border-gray-200">
                      <img
                        src={`data:image/png;base64,${forensics.annotatedImageBase64}`}
                        alt="Annotated document with suspicious regions highlighted"
                        className="w-full"
                      />
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </Section>

        {/* Metadata */}
        {(metadata?.creator || metadata?.producer || metadata?.warnings?.length > 0) && (
          <Section title="Document Metadata" icon={<FileSearch size={16} />} collapsible>
            <div className="grid grid-cols-2 gap-3">
              {metadata.creator && <InfoRow label="Creator" value={metadata.creator} />}
              {metadata.producer && <InfoRow label="Producer" value={metadata.producer} />}
              {metadata.creationDate && <InfoRow label="Created" value={metadata.creationDate} />}
              {metadata.modificationDate && <InfoRow label="Modified" value={metadata.modificationDate} />}
              {metadata.pdfVersion && <InfoRow label="PDF Version" value={metadata.pdfVersion} />}
              {metadata.pageCount && <InfoRow label="Pages" value={metadata.pageCount} />}
            </div>
            {metadata.warnings?.map((w, i) => (
              <div key={i} className="mt-2 text-xs text-amber-700 bg-amber-50 p-2.5 rounded border border-amber-200">
                ⚠ {w}
              </div>
            ))}
          </Section>
        )}

        {/* Evidence trail */}
        {evidence.length > 0 && (
          <Section title="Evidence & Scoring" icon={<Shield size={16} />} collapsible>
            <div className="space-y-2">
              {evidence.map((ev, i) => (
                <div key={i} className={`flex items-start gap-3 p-3 rounded-lg text-sm
                  ${ev.result === 'PASS' || ev.result === 'MATCH' ? 'bg-verified-50' :
                    ev.result === 'FAIL' || ev.result === 'MISMATCH' ? 'bg-forgery-50' : 'bg-amber-50'}
                `}>
                  <div className="flex-shrink-0 mt-0.5">
                    {(ev.result === 'PASS' || ev.result === 'MATCH') ? <CheckCircle2 size={14} className="text-verified-600" /> :
                     (ev.result === 'FAIL' || ev.result === 'MISMATCH') ? <XCircle size={14} className="text-forgery-600" /> :
                     <AlertTriangle size={14} className="text-amber-600" />}
                  </div>
                  <div className="flex-1">
                    <span className="font-semibold text-gray-800">{ev.check}</span>
                    <span className="text-gray-500 ml-2">{ev.description}</span>
                  </div>
                  <div className={`text-xs font-bold font-mono flex-shrink-0 ${ev.points >= 0 ? 'text-verified-600' : 'text-forgery-600'}`}>
                    {ev.points >= 0 ? '+' : ''}{ev.points}
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-3 pt-3 border-t border-gray-100 flex justify-between items-center">
              <span className="text-sm font-medium text-gray-600">Final Risk Score</span>
              <span className="text-lg font-bold text-gray-900">{analysis.riskScore} / 100</span>
            </div>
          </Section>
        )}
      </div>
    </div>
  )
}

function Section({ title, icon, children, collapsible = false }) {
  const [open, setOpen] = useState(true)
  return (
    <div className="card overflow-hidden">
      <div
        className={`px-6 py-4 border-b border-gray-100 flex items-center justify-between ${collapsible ? 'cursor-pointer hover:bg-gray-50' : ''}`}
        onClick={collapsible ? () => setOpen(s => !s) : undefined}
      >
        <h2 className="font-semibold text-gray-900 flex items-center gap-2 text-sm">
          <span className="text-brand-600">{icon}</span>
          {title}
        </h2>
        {collapsible && (
          <ChevronDown size={16} className={`text-gray-400 transition-transform ${open ? '' : '-rotate-90'}`} />
        )}
      </div>
      {open && <div className="p-6">{children}</div>}
    </div>
  )
}

function InfoRow({ label, value, ok, warn }) {
  return (
    <div className="min-w-0">
      <p className="text-xs font-medium text-gray-500 mb-0.5">{label}</p>
      <p className={`text-sm font-medium ${ok === true ? 'text-verified-700' : ok === false ? 'text-forgery-700' : 'text-gray-800'}`}>
        {value}
      </p>
    </div>
  )
}

function ForensicCard({ label, value, ok, warning }) {
  return (
    <div className={`p-3.5 rounded-lg border text-center ${
      ok ? 'bg-verified-50 border-verified-200' :
      warning ? 'bg-amber-50 border-amber-200' :
      'bg-gray-50 border-gray-200'
    }`}>
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className={`text-base font-bold ${ok ? 'text-verified-700' : warning ? 'text-amber-700' : 'text-gray-700'}`}>
        {value}
      </p>
    </div>
  )
}

import { Link } from 'react-router-dom'
import { Shield, QrCode, Globe, ScanLine, FileSearch, ArrowRight, CheckCircle2, ChevronDown } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function LandingPage() {
  const { user } = useAuth()

  return (
    <div className="animate-fade-in">
      {/* Hero */}
      <section className="bg-white border-b border-gray-100">
        <div className="max-w-6xl mx-auto px-6 py-20 sm:py-28 text-center">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-brand-50 text-brand-700 text-xs font-semibold rounded-full border border-brand-200 mb-6">
            <Shield size={13} />
            Document Authenticity Verification
          </div>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold text-gray-900 tracking-tight mb-6 leading-tight">
            Verify.{' '}
            <span className="text-brand-600">Detect.</span>{' '}
            Protect.
          </h1>
          <p className="text-lg sm:text-xl text-gray-500 max-w-2xl mx-auto mb-10 leading-relaxed">
            Automated certificate authenticity verification and document forgery risk assessment.
            Evidence-driven. Explainable. Deterministic.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Link
              to={user ? '/upload' : '/register'}
              className="btn-primary text-base px-7 py-3"
            >
              Verify a Document
              <ArrowRight size={18} />
            </Link>
            <a href="#how-it-works" className="btn-secondary text-base px-7 py-3">
              How It Works
              <ChevronDown size={18} />
            </a>
          </div>
        </div>
      </section>

      {/* Stats */}
      <section className="bg-gray-50 border-b border-gray-100">
        <div className="max-w-6xl mx-auto px-6 py-10">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-6">
            {[
              { value: '4', label: 'Verdict types' },
              { value: '9', label: 'Analysis stages' },
              { value: '0', label: 'LLM dependencies' },
              { value: '100%', label: 'Evidence-driven' },
            ].map(({ value, label }) => (
              <div key={label} className="text-center">
                <div className="text-3xl font-bold text-brand-600 mb-1">{value}</div>
                <div className="text-sm text-gray-500">{label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="bg-white border-b border-gray-100">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-gray-900 mb-4">How DocGuard Works</h2>
            <p className="text-gray-500 max-w-xl mx-auto">
              Nine automated verification stages produce a transparent, evidence-based result.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ icon, title, description }, i) => (
              <div key={i} className="card p-6">
                <div className="w-10 h-10 bg-brand-50 rounded-lg flex items-center justify-center text-brand-600 mb-4">
                  {icon}
                </div>
                <h3 className="font-semibold text-gray-900 mb-2">{title}</h3>
                <p className="text-sm text-gray-500 leading-relaxed">{description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Verdicts */}
      <section className="bg-gray-50 border-b border-gray-100">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <div className="text-center mb-14">
            <h2 className="text-3xl font-bold text-gray-900 mb-4">Four Possible Results</h2>
            <p className="text-gray-500 max-w-xl mx-auto">
              Every verdict is produced from actual checks — never from a black-box AI model.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {VERDICTS.map(({ emoji, label, desc, color }) => (
              <div key={label} className={`card p-5 border-l-4 ${color}`}>
                <div className="text-2xl mb-2">{emoji}</div>
                <div className="font-semibold text-gray-900 mb-1">{label}</div>
                <div className="text-xs text-gray-500 leading-relaxed">{desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="bg-brand-600">
        <div className="max-w-4xl mx-auto px-6 py-16 text-center">
          <h2 className="text-3xl font-bold text-white mb-4">
            Start verifying certificates today
          </h2>
          <p className="text-brand-200 mb-8 text-lg">
            Upload any certificate and get a detailed forensic report in seconds.
          </p>
          <Link
            to={user ? '/upload' : '/register'}
            className="inline-flex items-center gap-2 px-8 py-3.5 bg-white text-brand-700 font-bold rounded-lg hover:bg-brand-50 transition-colors text-base"
          >
            {user ? 'Verify a Document' : 'Create free account'}
            <ArrowRight size={18} />
          </Link>
        </div>
      </section>

      {/* Disclaimer */}
      <footer className="bg-gray-900 text-gray-400 text-center text-xs py-6 px-6">
        <p className="max-w-3xl mx-auto">
          DocGuard performs automated forensic screening. A "Verified" result means the document data was
          consistent with the configured verification source. It does not constitute legal proof of
          authenticity. High-risk documents should be manually verified with the issuing organization.
        </p>
        <p className="mt-3 text-gray-600">© {new Date().getFullYear()} DocGuard. Built for academic demonstration.</p>
      </footer>
    </div>
  )
}

const FEATURES = [
  {
    icon: <QrCode size={20} />,
    title: 'QR Code Detection',
    description: 'Automatically detects and decodes QR verification codes from PDFs and images using OpenCV.',
  },
  {
    icon: <Globe size={20} />,
    title: 'URL Security Analysis',
    description: 'Validates HTTPS, parses registered domains using tldextract, blocks private IPs, and follows redirect chains safely.',
  },
  {
    icon: <CheckCircle2 size={20} />,
    title: 'Trusted Domain Registry',
    description: 'Checks the QR destination against a configurable provider database. Never uses naive string matching.',
  },
  {
    icon: <FileSearch size={20} />,
    title: 'Official Data Retrieval',
    description: 'Safely fetches the official verification page and extracts authoritative certificate information.',
  },
  {
    icon: <ScanLine size={20} />,
    title: 'OCR Extraction',
    description: 'Extracts text from uploaded certificates and identifies name, ID, course, and date fields.',
  },
  {
    icon: <Shield size={20} />,
    title: 'Forensic Analysis',
    description: 'Error Level Analysis, noise consistency checks, and edge analysis detect image manipulation.',
  },
]

const VERDICTS = [
  {
    emoji: '🟢',
    label: 'Verified',
    desc: 'All checks pass. Document is consistent with the authoritative verification source.',
    color: 'border-green-500',
  },
  {
    emoji: '🟡',
    label: 'Suspicious',
    desc: 'Minor mismatches, uncertain domain, or incomplete verification data.',
    color: 'border-yellow-500',
  },
  {
    emoji: '🔴',
    label: 'Possible Forgery',
    desc: 'Critical field mismatches against the official record, or strong manipulation evidence.',
    color: 'border-red-500',
  },
  {
    emoji: '⚪',
    label: 'Unable to Verify',
    desc: 'No QR code, inaccessible verification page, or unsupported provider.',
    color: 'border-gray-300',
  },
]

import { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { useNavigate } from 'react-router-dom'
import { Upload, FileText, X, AlertCircle, CheckCircle2, Info } from 'lucide-react'
import { documentsAPI, analysisAPI } from '../services/api'
import ProgressStages from '../components/ProgressStages'

const MAX_SIZE_MB = 20
const ACCEPTED = { 'application/pdf': ['.pdf'], 'image/png': ['.png'], 'image/jpeg': ['.jpg', '.jpeg'] }

export default function UploadPage() {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [stage, setStage] = useState('idle') // idle | uploading | analyzing | done | error
  const [error, setError] = useState('')
  const [stages, setStages] = useState({})
  const [documentId, setDocumentId] = useState(null)

  const onDrop = useCallback((accepted, rejected) => {
    setError('')
    if (rejected.length > 0) {
      const err = rejected[0].errors[0]
      if (err.code === 'file-too-large') setError(`File too large. Max ${MAX_SIZE_MB}MB.`)
      else if (err.code === 'file-invalid-type') setError('Unsupported file type. Use PDF, PNG, or JPG.')
      else setError(err.message)
      return
    }
    if (accepted.length > 0) setFile(accepted[0])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED,
    maxSize: MAX_SIZE_MB * 1024 * 1024,
    maxFiles: 1,
    multiple: false,
  })

  const handleVerify = async () => {
    if (!file) return
    setError('')
    setStage('uploading')

    try {
      // 1. Upload file
      const uploadResult = await documentsAPI.upload(file, (evt) => {
        if (evt.total) setUploadProgress(Math.round((evt.loaded / evt.total) * 100))
      })

      const docId = uploadResult.document.id
      setDocumentId(docId)
      setStages({ fileValidated: true })
      setStage('analyzing')

      // 2. Start analysis
      await analysisAPI.start(docId)

      // 3. Poll for completion
      await pollAnalysis(docId)

    } catch (err) {
      setStage('error')
      setError(err.response?.data?.error || 'Verification failed. Please try again.')
    }
  }

  const pollAnalysis = async (docId) => {
    const maxAttempts = 40
    let attempt = 0

    while (attempt < maxAttempts) {
      await sleep(3000)
      attempt++

      try {
        const result = await analysisAPI.get(docId)
        const { document: doc, analysis } = result

        if (analysis?.stages) setStages(analysis.stages)

        if (doc.status === 'completed' || doc.status === 'failed') {
          setStage('done')
          navigate(`/results/${docId}`)
          return
        }
      } catch (err) {
        // Keep polling on transient errors
        console.warn('Poll error:', err.message)
      }
    }

    setStage('error')
    setError('Analysis is taking longer than expected. Check your dashboard for results.')
  }

  const sleep = (ms) => new Promise(r => setTimeout(r, ms))
  const removeFile = () => { setFile(null); setError(''); setStage('idle') }
  const formatSize = (bytes) => bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 / 1024).toFixed(2)} MB`

  const isProcessing = stage === 'uploading' || stage === 'analyzing'

  return (
    <div className="max-w-2xl mx-auto px-4 sm:px-6 py-10 animate-fade-in">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Verify a Document</h1>
        <p className="text-gray-500 mt-1 text-sm">Upload a certificate to begin authenticity verification</p>
      </div>

      {stage === 'idle' || stage === 'error' ? (
        <>
          {/* Drop zone */}
          <div
            {...getRootProps()}
            className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all duration-200
              ${isDragActive ? 'border-brand-500 bg-brand-50' : 'border-gray-300 bg-white hover:border-brand-400 hover:bg-gray-50'}
              ${file ? 'border-verified-400 bg-verified-50' : ''}
            `}
          >
            <input {...getInputProps()} id="document-upload" />
            <Upload size={32} className={`mx-auto mb-3 ${file ? 'text-verified-500' : 'text-gray-400'}`} />
            {isDragActive ? (
              <p className="text-brand-700 font-medium">Drop it here!</p>
            ) : (
              <>
                <p className="font-medium text-gray-700">Drag and drop your certificate here</p>
                <p className="text-sm text-gray-400 mt-1">or click to select a file</p>
              </>
            )}
            <div className="flex items-center justify-center gap-3 mt-4 text-xs text-gray-400">
              <span>PDF</span><span>·</span><span>PNG</span><span>·</span><span>JPG</span>
              <span>·</span><span>Max {MAX_SIZE_MB}MB</span>
            </div>
          </div>

          {/* Selected file */}
          {file && (
            <div className="mt-4 p-4 bg-white border border-gray-200 rounded-lg flex items-center gap-3">
              <div className="w-9 h-9 bg-brand-50 rounded-lg flex items-center justify-center">
                <FileText size={18} className="text-brand-600" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 truncate">{file.name}</p>
                <p className="text-xs text-gray-400">{formatSize(file.size)}</p>
              </div>
              <button onClick={removeFile} className="p-1.5 text-gray-400 hover:text-red-500 transition-colors rounded">
                <X size={16} />
              </button>
            </div>
          )}

          {/* Error */}
          {error && (
            <div className="mt-4 p-3.5 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2.5 text-sm text-red-700">
              <AlertCircle size={16} className="flex-shrink-0 mt-0.5" />
              {error}
            </div>
          )}

          {/* Info box */}
          <div className="mt-4 p-3.5 bg-blue-50 border border-blue-200 rounded-lg flex items-start gap-2.5 text-xs text-blue-700">
            <Info size={14} className="flex-shrink-0 mt-0.5" />
            <span>
              For best results, upload the original high-quality certificate file.
              Documents with QR verification codes will receive the most comprehensive analysis.
            </span>
          </div>

          <button
            onClick={handleVerify}
            disabled={!file}
            className="btn-primary w-full justify-center mt-6 py-3 text-base"
          >
            <CheckCircle2 size={18} />
            Start Verification
          </button>
        </>
      ) : (
        /* Processing state */
        <div className="card p-8">
          <div className="text-center mb-6">
            {stage === 'uploading' ? (
              <>
                <div className="text-2xl mb-2">📤</div>
                <h2 className="font-semibold text-gray-900">Uploading document...</h2>
                <p className="text-sm text-gray-500 mt-1">{uploadProgress}% uploaded</p>
                <div className="mt-3 w-full bg-gray-200 rounded-full h-1.5">
                  <div className="bg-brand-600 h-1.5 rounded-full transition-all" style={{ width: `${uploadProgress}%` }} />
                </div>
              </>
            ) : (
              <>
                <div className="text-2xl mb-2">🔍</div>
                <h2 className="font-semibold text-gray-900">Analyzing document</h2>
                <p className="text-sm text-gray-500 mt-1">This may take up to 60 seconds</p>
              </>
            )}
          </div>

          <ProgressStages stages={stages} isRunning={stage === 'analyzing'} />

          <p className="text-xs text-gray-400 text-center mt-5">
            Please do not close this page. You'll be redirected to results automatically.
          </p>
        </div>
      )}
    </div>
  )
}

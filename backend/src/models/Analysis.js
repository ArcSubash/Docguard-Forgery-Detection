const mongoose = require('mongoose');

const analysisSchema = new mongoose.Schema({
  documentId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'Document',
    required: true,
    index: true,
  },
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true,
  },

  // QR Detection Results
  qrAnalysis: {
    detected: { type: Boolean, default: false },
    url: { type: String, default: null },
    rawData: { type: String, default: null },
    error: { type: String, default: null },
  },

  // URL Security Analysis
  urlAnalysis: {
    https: { type: Boolean, default: null },
    trustedDomain: { type: Boolean, default: null },
    registeredDomain: { type: String, default: null },
    finalUrl: { type: String, default: null },
    finalDomain: { type: String, default: null },
    redirectCount: { type: Number, default: 0 },
    redirectChain: [{ url: String, status: Number, domain: String }],
    providerId: { type: mongoose.Schema.Types.ObjectId, ref: 'VerificationProvider', default: null },
    providerName: { type: String, default: null },
    safe: { type: Boolean, default: null },
    error: { type: String, default: null },
  },

  // Official verification page data
  officialData: {
    retrieved: { type: Boolean, default: false },
    name: { type: String, default: null },
    certificateId: { type: String, default: null },
    course: { type: String, default: null },
    issueDate: { type: String, default: null },
    completionDate: { type: String, default: null },
    institution: { type: String, default: null },
    credentialTitle: { type: String, default: null },
    status: { type: String, default: null },
    rawExtracted: { type: mongoose.Schema.Types.Mixed, default: {} },
    error: { type: String, default: null },
  },

  // OCR Results
  ocrResults: {
    success: { type: Boolean, default: false },
    rawText: { type: String, default: null },
    fields: {
      name: { type: String, default: null },
      certificateId: { type: String, default: null },
      course: { type: String, default: null },
      issueDate: { type: String, default: null },
      institution: { type: String, default: null },
    },
    confidence: { type: Number, default: null },
    error: { type: String, default: null },
  },

  // Field Comparison
  comparisonResults: {
    name: { match: Boolean, uploaded: String, official: String, similarity: Number },
    certificateId: { match: Boolean, uploaded: String, official: String },
    course: { match: Boolean, uploaded: String, official: String, similarity: Number },
    issueDate: { match: Boolean, uploaded: String, official: String },
    overallMatch: { type: Boolean, default: null },
  },

  // Image/Document Forensics
  forensicResults: {
    suspiciousRegions: [{
      x: Number, y: Number, w: Number, h: Number,
      reason: String, severity: String,
    }],
    elaScore: { type: Number, default: null },
    noiseScore: { type: Number, default: null },
    manipulationIndicators: [String],
    annotatedImageBase64: { type: String, default: null },
    overallSuspicion: { type: String, enum: ['LOW', 'MEDIUM', 'HIGH', null], default: null },
    error: { type: String, default: null },
  },

  // Metadata Analysis
  metadataResults: {
    creator: String,
    producer: String,
    author: String,
    creationDate: String,
    modificationDate: String,
    software: String,
    pdfVersion: String,
    pageCount: Number,
    hasEmbeddedFiles: Boolean,
    hasAnnotations: Boolean,
    hasIncrementalUpdates: Boolean,
    warnings: [String],
    raw: { type: mongoose.Schema.Types.Mixed, default: {} },
  },

  // Risk Scoring
  riskScore: { type: Number, default: null, min: 0, max: 100 },
  verdict: {
    type: String,
    enum: ['VERIFIED', 'NEEDS_REVIEW', 'SUSPICIOUS', 'POSSIBLE_FORGERY', 'UNABLE_TO_VERIFY', null],
    default: null,
  },

  // Evidence list for explainability
  evidence: [{
    check: String,
    result: String,
    points: Number,
    description: String,
  }],

  // Processing stages (for frontend progress tracking)
  stages: {
    fileValidated: { type: Boolean, default: false },
    qrDetected: { type: Boolean, default: false },
    urlAnalyzed: { type: Boolean, default: false },
    officialPageRetrieved: { type: Boolean, default: false },
    ocrCompleted: { type: Boolean, default: false },
    dataCompared: { type: Boolean, default: false },
    forensicsCompleted: { type: Boolean, default: false },
    riskCalculated: { type: Boolean, default: false },
  },

  processingError: { type: String, default: null },
  processingDuration: { type: Number, default: null }, // ms

}, { timestamps: true });

module.exports = mongoose.model('Analysis', analysisSchema);

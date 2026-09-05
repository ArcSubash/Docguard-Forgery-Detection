const mongoose = require('mongoose');

const documentSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true,
    index: true,
  },
  fileName: {
    type: String,
    required: true,
  },
  originalName: {
    type: String,
    required: true,
  },
  fileType: {
    type: String,
    enum: ['pdf', 'png', 'jpg', 'jpeg'],
    required: true,
  },
  mimeType: {
    type: String,
    required: true,
  },
  fileSize: {
    type: Number,
    required: true,
  },
  filePath: {
    type: String,
    required: true,
  },
  documentType: {
    type: String,
    default: 'certificate',
  },
  uploadDate: {
    type: Date,
    default: Date.now,
  },
  status: {
    type: String,
    enum: ['uploaded', 'processing', 'completed', 'failed'],
    default: 'uploaded',
  },
  riskScore: {
    type: Number,
    min: 0,
    max: 100,
    default: null,
  },
  verdict: {
    type: String,
    enum: ['VERIFIED', 'NEEDS_REVIEW', 'SUSPICIOUS', 'POSSIBLE_FORGERY', 'UNABLE_TO_VERIFY', null],
    default: null,
  },
  analysisId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'Analysis',
    default: null,
  },
  deletedAt: {
    type: Date,
    default: null,
  },
}, { timestamps: true });

// Soft-delete scope
documentSchema.index({ userId: 1, deletedAt: 1 });

module.exports = mongoose.model('Document', documentSchema);

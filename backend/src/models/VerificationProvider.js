const mongoose = require('mongoose');

const verificationProviderSchema = new mongoose.Schema({
  name: {
    type: String,
    required: true,
    unique: true,
    trim: true,
  },
  displayName: {
    type: String,
    required: true,
  },
  trustedDomains: [{
    type: String,
    lowercase: true,
    trim: true,
  }],
  allowedUrlPatterns: [String],
  verificationMethod: {
    type: String,
    enum: ['http', 'playwright', 'api'],
    default: 'http',
  },
  fieldSelectors: {
    type: mongoose.Schema.Types.Mixed,
    default: {},
    // Provider-specific CSS selectors / JSON paths for data extraction
  },
  providerClass: {
    type: String,
    default: 'generic',
    // Maps to Python provider class: 'coursera', 'cisco', 'generic', etc.
  },
  active: {
    type: Boolean,
    default: true,
  },
  description: String,
  logoUrl: String,
  createdAt: {
    type: Date,
    default: Date.now,
  },
  updatedAt: Date,
});

module.exports = mongoose.model('VerificationProvider', verificationProviderSchema);

/**
 * Seed script — run once to populate initial verification providers
 * Usage: node src/utils/seedProviders.js
 */
require('dotenv').config({ path: require('path').join(__dirname, '../../.env') });
const mongoose = require('mongoose');
const VerificationProvider = require('../models/VerificationProvider');

const providers = [
  {
    name: 'coursera',
    displayName: 'Coursera',
    trustedDomains: ['coursera.org', 'www.coursera.org'],
    allowedUrlPatterns: ['https://www.coursera.org/account/accomplishments/verify/*'],
    verificationMethod: 'http',
    providerClass: 'coursera',
    description: 'Online learning platform offering courses from universities and companies.',
    fieldSelectors: {
      name: '[data-e2e="certMetaData"] .css-recipient-name',
      course: '[data-e2e="certMetaData"] .css-course-name',
      certificateId: '[data-e2e="cert-id"]',
      issueDate: '[data-e2e="certMetaData"] .css-cert-date',
    },
    active: true,
  },
  {
    name: 'cisco_netacad',
    displayName: 'Cisco Networking Academy',
    trustedDomains: [],  // Admin must configure actual verified domain
    allowedUrlPatterns: [],
    verificationMethod: 'http',
    providerClass: 'generic',
    description: 'Cisco Networking Academy certificate verification. Configure trusted domains before use.',
    fieldSelectors: {},
    active: false,  // Disabled until admin configures trusted domains
  },
  {
    name: 'google_certificates',
    displayName: 'Google Career Certificates',
    trustedDomains: ['grow.google', 'learndigital.withgoogle.com'],
    allowedUrlPatterns: [],
    verificationMethod: 'http',
    providerClass: 'generic',
    description: 'Google Career Certificates verification.',
    fieldSelectors: {},
    active: true,
  },
];

async function seed() {
  await mongoose.connect(process.env.MONGO_URI || 'mongodb://localhost:27017/docguard');
  console.log('[Seed] Connected to MongoDB');

  for (const providerData of providers) {
    const existing = await VerificationProvider.findOne({ name: providerData.name });
    if (existing) {
      console.log(`[Seed] Provider "${providerData.name}" already exists — skipping.`);
    } else {
      await VerificationProvider.create(providerData);
      console.log(`[Seed] Created provider: ${providerData.displayName}`);
    }
  }

  console.log('[Seed] Done.');
  await mongoose.disconnect();
}

seed().catch(err => {
  console.error('[Seed] Error:', err.message);
  process.exit(1);
});

const axios = require('axios');
const Document = require('../models/Document');
const Analysis = require('../models/Analysis');
const AuditLog = require('../models/AuditLog');
const fs = require('fs');
const FormData = require('form-data');

const PYTHON_SERVICE_URL = process.env.PYTHON_SERVICE_URL || 'http://localhost:8000';

// POST /api/analysis/:documentId/start
const startAnalysis = async (req, res, next) => {
  let document;
  try {
    document = await Document.findOne({
      _id: req.params.documentId,
      userId: req.user._id,
      deletedAt: null,
    });

    if (!document) {
      return res.status(404).json({ error: 'Document not found.' });
    }

    if (document.status === 'processing') {
      return res.status(409).json({ error: 'Analysis is already in progress for this document.' });
    }

    if (!fs.existsSync(document.filePath)) {
      return res.status(400).json({ error: 'Uploaded file no longer exists. Please re-upload.' });
    }

    // Create analysis record
    const analysis = await Analysis.create({
      documentId: document._id,
      userId: req.user._id,
      stages: { fileValidated: true },
    });

    document.status = 'processing';
    document.analysisId = analysis._id;
    await document.save();

    await AuditLog.create({
      userId: req.user._id,
      documentId: document._id,
      action: 'ANALYSIS_STARTED',
      details: { analysisId: analysis._id },
    });

    // Respond immediately — analysis runs in background
    res.status(202).json({
      message: 'Analysis started.',
      analysisId: analysis._id,
      documentId: document._id,
    });

    // Run analysis asynchronously
    runAnalysis(document, analysis).catch(async (err) => {
      console.error('[Analysis] Background analysis failed:', err.message);
      try {
        await Analysis.findByIdAndUpdate(analysis._id, {
          processingError: err.message,
          verdict: 'UNABLE_TO_VERIFY',
        });
        await Document.findByIdAndUpdate(document._id, {
          status: 'failed',
          verdict: 'UNABLE_TO_VERIFY',
        });
      } catch {}
    });

  } catch (error) {
    if (document) {
      await Document.findByIdAndUpdate(document._id, { status: 'uploaded' }).catch(() => {});
    }
    next(error);
  }
};

async function runAnalysis(document, analysis) {
  const startTime = Date.now();

  try {
    // Call Python service
    const formData = new FormData();
    formData.append('file', fs.createReadStream(document.filePath), {
      filename: document.fileName,
      contentType: document.mimeType,
    });
    formData.append('document_id', document._id.toString());
    formData.append('file_type', document.fileType);

    // Fetch active providers list
    const VerificationProvider = require('../models/VerificationProvider');
    const providers = await VerificationProvider.find({ active: true });
    formData.append('providers', JSON.stringify(providers.map(p => ({
      id: p._id.toString(),
      name: p.name,
      trustedDomains: p.trustedDomains,
      providerClass: p.providerClass,
      fieldSelectors: p.fieldSelectors,
    }))));

    const response = await axios.post(`${PYTHON_SERVICE_URL}/analyze`, formData, {
      headers: formData.getHeaders(),
      timeout: 120000, // 2 minute timeout
    });

    const result = response.data;
    const duration = Date.now() - startTime;

    // Update analysis with results
    const updateData = {
      qrAnalysis: result.qr || {},
      urlAnalysis: result.urlAnalysis || {},
      officialData: result.officialData || {},
      ocrResults: result.ocrResults || {},
      comparisonResults: result.comparison || {},
      forensicResults: result.forensics || {},
      metadataResults: result.metadata || {},
      riskScore: result.riskScore,
      verdict: result.verdict,
      evidence: result.evidence || [],
      stages: result.stages || {},
      processingDuration: duration,
    };

    await Analysis.findByIdAndUpdate(analysis._id, updateData);
    await Document.findByIdAndUpdate(document._id, {
      status: 'completed',
      verdict: result.verdict,
      riskScore: result.riskScore,
    });

    await AuditLog.create({
      userId: document.userId,
      documentId: document._id,
      action: 'RESULT_GENERATED',
      details: { verdict: result.verdict, riskScore: result.riskScore },
    });

  } catch (error) {
    console.error(`[Analysis] Background analysis failed. Request failed with:`, error.message);
    if (error.response) {
      console.error(`[Analysis] Response Data:`, JSON.stringify(error.response.data, null, 2));
    }
    const duration = Date.now() - startTime;
    const errMsg = error.response?.data?.detail || error.message;

    await Analysis.findByIdAndUpdate(analysis._id, {
      processingError: errMsg,
      processingDuration: duration,
      verdict: 'UNABLE_TO_VERIFY',
    });
    await Document.findByIdAndUpdate(document._id, {
      status: 'failed',
      verdict: 'UNABLE_TO_VERIFY',
    });

    throw error;
  }
}

// GET /api/analysis/:documentId
const getAnalysis = async (req, res, next) => {
  try {
    const document = await Document.findOne({
      _id: req.params.documentId,
      userId: req.user._id,
      deletedAt: null,
    });

    if (!document) {
      return res.status(404).json({ error: 'Document not found.' });
    }

    if (!document.analysisId) {
      return res.status(404).json({ error: 'No analysis found for this document.' });
    }

    const analysis = await Analysis.findById(document.analysisId);
    if (!analysis) {
      return res.status(404).json({ error: 'Analysis record not found.' });
    }

    res.json({
      analysis,
      document: {
        id: document._id,
        originalName: document.originalName,
        fileType: document.fileType,
        status: document.status,
        verdict: document.verdict,
        riskScore: document.riskScore,
      },
    });
  } catch (error) {
    next(error);
  }
};

module.exports = { startAnalysis, getAnalysis };

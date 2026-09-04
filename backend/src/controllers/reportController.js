const Document = require('../models/Document');
const Analysis = require('../models/Analysis');
const AuditLog = require('../models/AuditLog');

// GET /api/reports/:documentId
const getReport = async (req, res, next) => {
  try {
    const document = await Document.findOne({
      _id: req.params.documentId,
      userId: req.user._id,
      deletedAt: null,
    });

    if (!document) return res.status(404).json({ error: 'Document not found.' });
    if (!document.analysisId) return res.status(404).json({ error: 'No analysis available for this document.' });

    const analysis = await Analysis.findById(document.analysisId);
    if (!analysis) return res.status(404).json({ error: 'Analysis not found.' });

    await AuditLog.create({
      userId: req.user._id,
      documentId: document._id,
      action: 'REPORT_GENERATED',
    });

    res.json({
      report: {
        generatedAt: new Date().toISOString(),
        document: {
          id: document._id,
          originalName: document.originalName,
          fileType: document.fileType,
          fileSize: document.fileSize,
          uploadDate: document.uploadDate,
        },
        verdict: analysis.verdict,
        riskScore: analysis.riskScore,
        qr: analysis.qrAnalysis,
        urlAnalysis: analysis.urlAnalysis,
        officialData: analysis.officialData,
        uploadedData: analysis.ocrResults?.fields,
        comparison: analysis.comparisonResults,
        forensics: analysis.forensicResults,
        metadata: analysis.metadataResults,
        evidence: analysis.evidence,
        stages: analysis.stages,
        processingDuration: analysis.processingDuration,
        disclaimer: 'This report provides automated forensic screening and should not be considered absolute proof of authenticity or forgery. High-risk documents should be manually verified with the issuing organization.',
      },
    });
  } catch (error) {
    next(error);
  }
};

module.exports = { getReport };

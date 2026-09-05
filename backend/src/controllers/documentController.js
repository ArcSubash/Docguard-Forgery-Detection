const path = require('path');
const fs = require('fs');
const Document = require('../models/Document');
const Analysis = require('../models/Analysis');
const AuditLog = require('../models/AuditLog');

// POST /api/documents/upload
const uploadDocument = async (req, res, next) => {
  try {
    if (!req.file) {
      return res.status(400).json({ error: 'No file uploaded.' });
    }

    const ext = path.extname(req.file.originalname).toLowerCase().replace('.', '');
    const fileType = ext === 'jpeg' ? 'jpg' : ext;

    const document = await Document.create({
      userId: req.user._id,
      fileName: req.file.filename,
      originalName: req.file.originalname,
      fileType,
      mimeType: req.file.mimetype,
      fileSize: req.file.size,
      filePath: req.file.path,
      status: 'uploaded',
    });

    await AuditLog.create({
      userId: req.user._id,
      documentId: document._id,
      action: 'DOCUMENT_UPLOADED',
      ipAddress: req.ip,
      details: { originalName: req.file.originalname, fileSize: req.file.size },
    });

    res.status(201).json({
      message: 'Document uploaded successfully.',
      document: {
        id: document._id,
        fileName: document.fileName,
        originalName: document.originalName,
        fileType: document.fileType,
        fileSize: document.fileSize,
        status: document.status,
        uploadDate: document.uploadDate,
      },
    });
  } catch (error) {
    // Clean up file on error
    if (req.file && fs.existsSync(req.file.path)) {
      try { fs.unlinkSync(req.file.path); } catch {}
    }
    next(error);
  }
};

// GET /api/documents
const getDocuments = async (req, res, next) => {
  try {
    const page = parseInt(req.query.page) || 1;
    const limit = Math.min(parseInt(req.query.limit) || 10, 50);
    const skip = (page - 1) * limit;

    const query = { userId: req.user._id, deletedAt: null };

    const [documents, total] = await Promise.all([
      Document.find(query)
        .sort({ uploadDate: -1 })
        .skip(skip)
        .limit(limit)
        .select('-filePath'),
      Document.countDocuments(query),
    ]);

    // Stats
    const stats = await Document.aggregate([
      { $match: { userId: req.user._id, deletedAt: null } },
      { $group: { _id: '$verdict', count: { $sum: 1 } } },
    ]);

    const statsMap = { total: 0, VERIFIED: 0, NEEDS_REVIEW: 0, SUSPICIOUS: 0, POSSIBLE_FORGERY: 0, UNABLE_TO_VERIFY: 0 };
    stats.forEach(s => {
      if (s._id && statsMap.hasOwnProperty(s._id)) statsMap[s._id] = s.count;
      statsMap.total += s.count;
    });

    res.json({
      documents,
      pagination: { page, limit, total, pages: Math.ceil(total / limit) },
      stats: statsMap,
    });
  } catch (error) {
    next(error);
  }
};

// GET /api/documents/:id
const getDocument = async (req, res, next) => {
  try {
    const document = await Document.findOne({
      _id: req.params.id,
      userId: req.user._id,
      deletedAt: null,
    }).select('-filePath');

    if (!document) {
      return res.status(404).json({ error: 'Document not found.' });
    }

    res.json({ document });
  } catch (error) {
    next(error);
  }
};

// DELETE /api/documents/:id
const deleteDocument = async (req, res, next) => {
  try {
    const document = await Document.findOne({
      _id: req.params.id,
      userId: req.user._id,
      deletedAt: null,
    });

    if (!document) {
      return res.status(404).json({ error: 'Document not found.' });
    }

    // Soft delete
    document.deletedAt = new Date();
    await document.save();

    // Clean up uploaded file
    if (document.filePath && fs.existsSync(document.filePath)) {
      try { fs.unlinkSync(document.filePath); } catch {}
    }

    await AuditLog.create({
      userId: req.user._id,
      documentId: document._id,
      action: 'DOCUMENT_DELETED',
      ipAddress: req.ip,
    });

    res.json({ message: 'Document deleted successfully.' });
  } catch (error) {
    next(error);
  }
};

module.exports = { uploadDocument, getDocuments, getDocument, deleteDocument };

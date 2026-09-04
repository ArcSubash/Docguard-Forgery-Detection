const multer = require('multer');
const path = require('path');
const fs = require('fs');
const { v4: uuidv4 } = require('uuid');

const UPLOAD_DIR = path.join(__dirname, '../../uploads');
if (!fs.existsSync(UPLOAD_DIR)) {
  fs.mkdirSync(UPLOAD_DIR, { recursive: true });
}

const MAX_FILE_SIZE = (parseInt(process.env.MAX_FILE_SIZE_MB) || 20) * 1024 * 1024;

const ALLOWED_MIME_TYPES = {
  'application/pdf': 'pdf',
  'image/png': 'png',
  'image/jpeg': 'jpg',
  'image/jpg': 'jpg',
};

const ALLOWED_EXTENSIONS = ['.pdf', '.png', '.jpg', '.jpeg'];

// Magic bytes for file signature validation
const FILE_SIGNATURES = {
  pdf: { bytes: [0x25, 0x50, 0x44, 0x46], ext: 'pdf' },      // %PDF
  png: { bytes: [0x89, 0x50, 0x4E, 0x47], ext: 'png' },      // PNG
  jpg: { bytes: [0xFF, 0xD8, 0xFF], ext: 'jpg' },             // JPEG
};

function validateMagicBytes(filePath, expectedType) {
  try {
    const fd = fs.openSync(filePath, 'r');
    const buffer = Buffer.alloc(8);
    fs.readSync(fd, buffer, 0, 8, 0);
    fs.closeSync(fd);

    if (expectedType === 'pdf') {
      return buffer[0] === 0x25 && buffer[1] === 0x50 && buffer[2] === 0x44 && buffer[3] === 0x46;
    }
    if (expectedType === 'png') {
      return buffer[0] === 0x89 && buffer[1] === 0x50 && buffer[2] === 0x4E && buffer[3] === 0x47;
    }
    if (expectedType === 'jpg' || expectedType === 'jpeg') {
      return buffer[0] === 0xFF && buffer[1] === 0xD8 && buffer[2] === 0xFF;
    }
    return false;
  } catch {
    return false;
  }
}

const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, UPLOAD_DIR);
  },
  filename: (req, file, cb) => {
    // Never use original filename — generate safe random name
    const ext = path.extname(file.originalname).toLowerCase();
    const safeName = `${uuidv4()}${ext}`;
    cb(null, safeName);
  },
});

const fileFilter = (req, file, cb) => {
  const ext = path.extname(file.originalname).toLowerCase();

  // Check extension
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    return cb(new Error(`Unsupported file extension: ${ext}. Allowed: ${ALLOWED_EXTENSIONS.join(', ')}`), false);
  }

  // Check MIME type
  if (!ALLOWED_MIME_TYPES[file.mimetype]) {
    return cb(new Error(`Unsupported file type: ${file.mimetype}`), false);
  }

  cb(null, true);
};

const upload = multer({
  storage,
  fileFilter,
  limits: {
    fileSize: MAX_FILE_SIZE,
    files: 1,
  },
});

// Post-upload magic bytes validation middleware
const validateFileMagicBytes = (req, res, next) => {
  if (!req.file) return next();

  const ext = path.extname(req.file.originalname).toLowerCase().replace('.', '');
  const typeMap = { 'jpeg': 'jpg', 'jpg': 'jpg', 'png': 'png', 'pdf': 'pdf' };
  const fileType = typeMap[ext];

  if (!validateMagicBytes(req.file.path, fileType)) {
    // Remove invalid file
    try { fs.unlinkSync(req.file.path); } catch {}
    return res.status(400).json({
      error: 'File content does not match its declared type. The file may be corrupted or misnamed.',
    });
  }

  // Attach fileType for downstream use
  req.file.detectedType = fileType;
  next();
};

// Handle multer errors
const handleUploadError = (err, req, res, next) => {
  if (err instanceof multer.MulterError) {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(413).json({
        error: `File too large. Maximum allowed size is ${process.env.MAX_FILE_SIZE_MB || 20}MB.`,
      });
    }
    return res.status(400).json({ error: `Upload error: ${err.message}` });
  }
  if (err) {
    return res.status(400).json({ error: err.message });
  }
  next();
};

module.exports = { upload, validateFileMagicBytes, handleUploadError, UPLOAD_DIR };

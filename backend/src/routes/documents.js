const express = require('express');
const { authMiddleware } = require('../middleware/authMiddleware');
const { upload, validateFileMagicBytes, handleUploadError } = require('../middleware/fileValidator');
const { uploadDocument, getDocuments, getDocument, deleteDocument } = require('../controllers/documentController');

const router = express.Router();

router.use(authMiddleware);

router.post('/upload',
  upload.single('document'),
  handleUploadError,
  validateFileMagicBytes,
  uploadDocument
);

router.get('/', getDocuments);
router.get('/:id', getDocument);
router.delete('/:id', deleteDocument);

module.exports = router;

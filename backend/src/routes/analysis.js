const express = require('express');
const { authMiddleware } = require('../middleware/authMiddleware');
const { startAnalysis, getAnalysis } = require('../controllers/analysisController');

const router = express.Router();

router.use(authMiddleware);

router.post('/:documentId/start', startAnalysis);
router.get('/:documentId', getAnalysis);

module.exports = router;

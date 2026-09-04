const express = require('express');
const { authMiddleware } = require('../middleware/authMiddleware');
const { getReport } = require('../controllers/reportController');

const router = express.Router();
router.use(authMiddleware);
router.get('/:documentId', getReport);
module.exports = router;

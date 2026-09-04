const express = require('express');
const { authMiddleware, adminMiddleware } = require('../middleware/authMiddleware');
const { getProviders, getProvider, createProvider, updateProvider, deleteProvider } = require('../controllers/providerController');

const router = express.Router();

router.get('/', getProviders);
router.get('/:id', getProvider);

// Admin-only routes
router.use(authMiddleware, adminMiddleware);
router.post('/', createProvider);
router.put('/:id', updateProvider);
router.delete('/:id', deleteProvider);

module.exports = router;

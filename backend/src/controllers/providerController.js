const VerificationProvider = require('../models/VerificationProvider');
const AuditLog = require('../models/AuditLog');

// GET /api/providers
const getProviders = async (req, res, next) => {
  try {
    const providers = await VerificationProvider.find({ active: true })
      .select('-fieldSelectors');
    res.json({ providers });
  } catch (error) {
    next(error);
  }
};

// GET /api/providers/:id
const getProvider = async (req, res, next) => {
  try {
    const provider = await VerificationProvider.findById(req.params.id);
    if (!provider) return res.status(404).json({ error: 'Provider not found.' });
    res.json({ provider });
  } catch (error) {
    next(error);
  }
};

// POST /api/providers (admin only)
const createProvider = async (req, res, next) => {
  try {
    const provider = await VerificationProvider.create(req.body);
    await AuditLog.create({
      userId: req.user._id,
      action: 'PROVIDER_CREATED',
      details: { providerName: provider.name },
    });
    res.status(201).json({ message: 'Provider created.', provider });
  } catch (error) {
    next(error);
  }
};

// PUT /api/providers/:id (admin only)
const updateProvider = async (req, res, next) => {
  try {
    const provider = await VerificationProvider.findByIdAndUpdate(
      req.params.id,
      { ...req.body, updatedAt: new Date() },
      { new: true, runValidators: true }
    );
    if (!provider) return res.status(404).json({ error: 'Provider not found.' });
    await AuditLog.create({
      userId: req.user._id,
      action: 'PROVIDER_UPDATED',
      details: { providerName: provider.name, changes: Object.keys(req.body) },
    });
    res.json({ message: 'Provider updated.', provider });
  } catch (error) {
    next(error);
  }
};

// DELETE /api/providers/:id (admin only)
const deleteProvider = async (req, res, next) => {
  try {
    const provider = await VerificationProvider.findByIdAndDelete(req.params.id);
    if (!provider) return res.status(404).json({ error: 'Provider not found.' });
    res.json({ message: 'Provider deleted.' });
  } catch (error) {
    next(error);
  }
};

module.exports = { getProviders, getProvider, createProvider, updateProvider, deleteProvider };

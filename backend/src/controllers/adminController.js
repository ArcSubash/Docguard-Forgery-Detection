const User = require('../models/User');
const Document = require('../models/Document');
const AuditLog = require('../models/AuditLog');
const VerificationProvider = require('../models/VerificationProvider');

// GET /api/admin/stats
const getStats = async (req, res, next) => {
  try {
    const [totalUsers, totalDocs, verdictStats, recentLogs] = await Promise.all([
      User.countDocuments(),
      Document.countDocuments({ deletedAt: null }),
      Document.aggregate([
        { $match: { deletedAt: null, verdict: { $ne: null } } },
        { $group: { _id: '$verdict', count: { $sum: 1 } } },
      ]),
      AuditLog.find().sort({ timestamp: -1 }).limit(20).populate('userId', 'name email'),
    ]);

    const stats = { VERIFIED: 0, NEEDS_REVIEW: 0, SUSPICIOUS: 0, POSSIBLE_FORGERY: 0, UNABLE_TO_VERIFY: 0 };
    verdictStats.forEach(s => { if (s._id && stats.hasOwnProperty(s._id)) stats[s._id] = s.count; });

    res.json({ totalUsers, totalDocs, verdictStats: stats, recentLogs });
  } catch (error) {
    next(error);
  }
};

// GET /api/admin/users
const getUsers = async (req, res, next) => {
  try {
    const users = await User.find().sort({ createdAt: -1 }).limit(100);
    res.json({ users });
  } catch (error) {
    next(error);
  }
};

// PUT /api/admin/users/:id/role
const updateUserRole = async (req, res, next) => {
  try {
    const { role } = req.body;
    if (!['user', 'admin'].includes(role)) {
      return res.status(400).json({ error: 'Invalid role.' });
    }
    const user = await User.findByIdAndUpdate(req.params.id, { role }, { new: true });
    if (!user) return res.status(404).json({ error: 'User not found.' });
    res.json({ message: 'User role updated.', user });
  } catch (error) {
    next(error);
  }
};

module.exports = { getStats, getUsers, updateUserRole };

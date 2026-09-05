/**
 * Reset password or create admin CLI utility
 * Usage:
 *   node reset_password.js <email> <new_password>
 * Example:
 *   node reset_password.js subash11rc@gmail.com Admin@1234
 */
require('dotenv').config();
const mongoose = require('mongoose');
const User = require('./src/models/User');

async function resetPassword() {
  const args = process.argv.slice(2);
  const email = args[0] || 'subash11rc@gmail.com';
  const newPassword = args[1] || 'Admin@1234';

  console.log(`Connecting to MongoDB...`);
  await mongoose.connect(process.env.MONGO_URI || 'mongodb://localhost:27017/docguard');
  console.log(`Connected to MongoDB.`);

  let user = await User.findOne({ email: email.toLowerCase() }).select('+passwordHash');
  if (!user) {
    console.log(`User ${email} not found. Creating user as admin...`);
    user = new User({
      name: email.split('@')[0],
      email: email.toLowerCase(),
      passwordHash: newPassword,
      role: 'admin',
    });
    await user.save();
    console.log(`✅ Created user ${email} (role: admin) with password: ${newPassword}`);
  } else {
    user.passwordHash = newPassword;
    await user.save();
    console.log(`✅ Password for ${email} successfully reset to: ${newPassword}`);
  }

  await mongoose.disconnect();
}

resetPassword().catch((err) => {
  console.error('❌ Error resetting password:', err);
  process.exit(1);
});

require('dotenv').config();
const app = require('./src/app');
const connectDB = require('./src/config/db');

// For Vercel Serverless Functions, we connect to DB but don't call app.listen
connectDB().catch((err) => {
  console.error('[DocGuard Backend] Failed to connect to MongoDB:', err.message);
});

if (process.env.NODE_ENV !== 'production') {
  const PORT = process.env.PORT || 5000;
  app.listen(PORT, () => {
    console.log(`[DocGuard Backend] Server running on port ${PORT}`);
    console.log(`[DocGuard Backend] Environment: ${process.env.NODE_ENV || 'development'}`);
  });
}

module.exports = app;

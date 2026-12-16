// Sample Node.js service for the secure-cicd reference project.
//
// SECURITY NOTE: This file contains intentionally flagged patterns (commented out)
// so that gitleaks, trufflehog, and CodeQL have something to detect. See
// docs/remediation-guide.md for how to remediate each finding class.

require('dotenv').config(); // loads .env in development; production uses injected env vars

const express = require('express');
const helmet = require('helmet');
const winston = require('winston');

const app = express();

// SECURITY: helmet sets safe HTTP headers (CSP, X-Content-Type-Options, etc.)
app.use(helmet());

// Structured logging
const logger = winston.createLogger({
  level: 'info',
  format: winston.format.json(),
  transports: [new winston.transports.Console()],
});

// ANTI-PATTERN: hardcoded secret (detected by gitleaks/trufflehog)
// CORRECT PATTERN: read from environment at runtime
// const apiKey = process.env.API_KEY;

app.get('/health', (req, res) => {
  logger.info('health check requested');
  res.json({ status: 'ok' });
});

app.listen(3000, () => {
  logger.info('Server listening on port 3000');
});

module.exports = app;
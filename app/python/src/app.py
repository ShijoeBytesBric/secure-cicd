"""Sample Python service for the secure-cicd reference project.

SECURITY NOTE: This file contains intentionally flagged patterns (commented out)
so that gitleaks, trufflehog, and CodeQL have something to detect. See
docs/remediation-guide.md for how to remediate each finding class.
"""
import os
from dotenv import load_dotenv
from flask import Flask, jsonify

# Load .env in development; production uses injected environment variables
load_dotenv()

app = Flask(__name__)

# ANTI-PATTERN: hardcoded secret (detected by gitleaks/trufflehog)
# api_key = "«redacted:sk-…»"

# CORRECT PATTERN: read from environment at runtime
api_key = os.environ.get("API_KEY")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
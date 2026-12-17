#!/usr/bin/env bash
set -euo pipefail
echo "=== BLACK TIGER v4.0.0 iOS / iPadOS Capacitor Setup ==="
npm run build
npx cap sync ios || echo "Run on macOS with Xcode & CocoaPods installed."

# Git Workflow Guide

## Branching Model
- `main`: Stable production-ready code
- `develop`: Integration branch for completed features
- `feature/*`, `fix/*`, `docs/*`: Short-lived branches created from `develop`

## Rules
1. Never commit directly to `main` or `develop`.
2. Keep commits small and use descriptive messages.
3. Open a Pull Request into `develop` with summary, implementation details, and test evidence.
4. Never commit `.env`, passwords, API keys, or tokens.


Line added on conflict-demo branch

Line added directly on develop

MISTAKE TO REVERT

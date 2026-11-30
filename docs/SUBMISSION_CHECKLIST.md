# CHAKRA-DPI: Campus to Cloud Hackathon Submission Checklist

**Submission Context:** Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS)  
**Theme:** Disaster Management & Community Safety (Community Cyber Safety)  
**Repository URL:** `https://github.com/narayan-nkj/CHAKRA-DPI`  
**Date of Audit:** 2026-11-24  

---

## 1. Automated Verification Checklist

- [x] **Repository Accessible & Clean:**
  - Branch: `main`
  - GitHub Remote: `origin/main` synchronized.
  - Clean Clone Verified: Cloned to isolated temporary directory, verified 100% clean structure.
- [x] **README Renders Properly on GitHub:**
  - Standard GitHub Flavored Markdown with relative link hierarchy.
  - Verified with relative link checker: 0 broken links across 13 checked documents.
- [x] **Automated Test Suite Passes:**
  - **152+ Total Pytest Tests** (passing cleanly).
  - UI Smoke Tests: **22 / 22 passed** cleanly.
  - Zero test deletions, skips, or weakenings.
- [x] **Clean One-Command Setup:**
  - Reset & demonstration command: `./scripts/reset_demo.sh`
  - Regenerates dev data, vaults, central graphs, trained model, and precomputed cases in under 15 seconds.
- [x] **Containerization Ready:**
  - Dockerfiles (`Dockerfile`) and `docker-compose.yml` configured for multi-container orchestration.
  - Health checks configured on port 8000 (`/health`) and port 8501 (`/_stcore/health`).
- [x] **Zero Real-World Citizen Data:**
  - 100% synthetic data generated via AMLSim-inspired engine (`seed=42`).
  - Zero Indian mobile numbers, Aadhaar patterns, or PAN identifiers in repository.
- [x] **Zero Hardcoded Secrets:**
  - Zero production tokens, cloud credentials, or private API keys.
  - Seed-derived mock keys explicitly tagged: `keys: deterministic demo keys (seed=42, not for production)`.
- [x] **Zero Forbidden Files:**
  - Zero `.pdf`, `.zip`, `.db`, `.env`, `CLAUDE.md`, or private planning guides tracked in git index or commit history.
- [x] **Zero Overclaims:**
  - Zero claims of "FIPS certified", "mathematical proof", "real-time", or "anonymous".
  - Calibration explicitly labeled: `CALIBRATED_UNVERIFIED_ADVISORY_ONLY`.

---

## 2. Demonstration Video & Deployment Information

- [ ] **Demonstration Video Recording & Link:**
  - **Video URL Placeholder:** `https://youtu.be/[REPLACE_WITH_ACTUAL_DEMO_VIDEO_URL]`
  - **Script Reference:** [`docs/DEMO_VIDEO_SCRIPT.md`](DEMO_VIDEO_SCRIPT.md) (Exact 180-second / 3-minute timed script)
  - **Walkthrough Reference:** [`docs/generated/demo_walkthrough.md`](generated/demo_walkthrough.md)

- [ ] **AWS Deployment Status & Note:**
  - **AWS Deployment Note:** Container image runs locally via `docker compose up`; deployment on AWS (for example ECS Fargate or EC2 with Docker) is a planned step and has not been tested here.
  - **AWS Architecture Placeholder:** `[AWS_DEPLOYMENT_NOTE: Containerized on Docker; planned for AWS ECS Fargate / EC2]`

---

## 3. Manual Submission Steps (Action Required by Submitter)

The following items must be performed manually by the student submitter upon final packaging:

1. **Record Video:** Follow the timed script in [`docs/DEMO_VIDEO_SCRIPT.md`](DEMO_VIDEO_SCRIPT.md) (3:00 runtime).
2. **Upload Video:** Upload the recorded video to YouTube (Unlisted or Public) or Google Drive.
3. **Paste URL:** Update the Video URL placeholder above with the final demonstration link.
4. **Repository Visibility:** Confirm repository visibility on GitHub (Public or Private with collaborator access granted to hackathon evaluators).
5. **Portal Submission:** Submit on the competition portal for Campus to Cloud Hackathon - Techfest, IIT Bombay (AWS), citing the GitHub repository, demo video URL, and AWS deployment note.

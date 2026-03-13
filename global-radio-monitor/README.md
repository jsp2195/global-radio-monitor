# Global Radio Monitor

## 1. Overview
Global Radio Monitor is a 24/7 automated intelligence pipeline that listens to thousands of radio stations worldwide during each station's local morning news window, transcribes live content in memory, extracts factual headlines with Claude, and publishes a daily global briefing in a password-protected dashboard.

## 2. How It Works
1. **Station Discovery:** Pulls live stations from radio-browser.info and resolves reliable timezones.
2. **Local-Time Scheduling:** Every 5 minutes, selects stations currently between 6:00–9:00 AM local time.
3. **In-Memory Capture + Transcription:** Streams audio through ffmpeg directly to PCM bytes and transcribes with faster-whisper (no audio files on disk).
4. **News Extraction:** Sends transcripts to Claude for structured per-station news summaries.
5. **Daily Digest:** Aggregates all station summaries into a regional/global digest and serves it via FastAPI.

## 3. Prerequisites
- Linux VPS (recommended: Hetzner CX32, Ubuntu 22.04)
- Docker and Docker Compose
- Anthropic API key: https://claude.ai/account/keys
- ffmpeg (installed by `deploy/setup.sh`)

## 4. Quick Deploy (VPS)
```bash
git clone https://github.com/yourname/global-radio-monitor
cd global-radio-monitor
chmod +x deploy/setup.sh
sudo ./deploy/setup.sh
```
Then open `http://your-server-ip`.

## 5. Manual Setup (local development)
```bash
git clone https://github.com/yourname/global-radio-monitor
cd global-radio-monitor
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and set required variables
python main.py
```
Open `http://localhost:8080`.

## 6. Scaling Guide
| Target Scale | MAX_CONCURRENT_STREAMS | Capture Duration | Recommended Whisper | Notes |
|---|---:|---:|---|---|
| 50 stations | 20 | 600s | small | low-cost dev |
| 500 stations | 50 | 900s | medium | baseline production |
| 5,000 stations | 150 | 1200s | medium/large-v3 | split workers |
| 20,000 stations | 400+ | 1800s | large-v3 (GPU) | multi-node architecture |

## 7. Cost Estimates
| Scale | VPS | Anthropic API | Total/mo |
|---|---|---|---|
| 100 stations/day | $9 (Hetzner CX22) | ~$5 | ~$14 |
| 1,000 stations/day | $18 (Hetzner CX32) | ~$50 | ~$68 |
| 5,000 stations/day | $38 (Hetzner CX52) | ~$250 | ~$288 |
| 20,000 stations/day | GPU VPS $150+ | ~$1,000 | ~$1,150+ |

## 8. GPU Acceleration
Set:
```env
WHISPER_DEVICE=cuda
WHISPER_MODEL_SIZE=large-v3
```
Run with NVIDIA Container Toolkit and GPU-enabled Docker runtime.

## 9. Dashboard Guide
- **Digest page:** global top stories, regional breakdown, emergency banner, and stats.
- **Station page:** per-station top story, headlines, transcript, and 7-day history.
- **Status page:** active captures, throughput, and uptime.

## 10. Troubleshooting
- **No stations dispatching:** verify timezone resolution and morning window config.
- **ffmpeg failures:** validate stream URLs and host/container ffmpeg availability.
- **Anthropic errors:** confirm API key and account limits.
- **Dashboard auth failures:** verify `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD` in `.env`.
- **Slow transcription:** reduce model size or switch to CUDA GPU.

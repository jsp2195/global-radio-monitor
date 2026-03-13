"""Per-station transcript analysis via Claude."""
from __future__ import annotations

import asyncio
import json
import smtplib
from datetime import datetime
from email.message import EmailMessage
from typing import Any

from anthropic import Anthropic, RateLimitError

from config import config
from utils.logger import get_logger

logger = get_logger(__name__)
client = Anthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are a professional news analyst monitoring global radio broadcasts for a world intelligence briefing.
Extract ONLY factual news content from the radio transcript provided.

IGNORE completely: music lyrics, DJ chatter, advertisements, station IDs, sports scores
(unless a major championship), routine weather (unless extreme or emergency), call-in shows,
entertainment gossip, and promotional content.

EXTRACT and structure: breaking news, political events, government decisions, economic news,
financial market events, disasters (natural or man-made), international relations, crime
(major incidents only), public health alerts, environmental events, infrastructure failures,
elections, protests, and any event of clear regional or global significance.

IMPORTANT RULES:
- Only report what was explicitly stated in the transcript. Do not infer or add context.
- Include specific numbers, names, and locations exactly as stated.
- If a story is mentioned multiple times, include it only once with the fullest detail available.
- If the transcript contains no news (pure music, static, foreign language you cannot parse), set has_news to false.
- Confidence score reflects how clearly the story was stated (0.0 = vague mention, 1.0 = detailed report).

Return ONLY valid JSON matching this exact schema. No markdown formatting, no commentary, no preamble:
{
  "has_news": true,
  "headlines": [
    {
      "title": "Concise headline, maximum 15 words",
      "summary": "2-3 sentences with specific facts, names, numbers as stated on air",
      "category": "politics|economy|crime|health|environment|international|disaster|infrastructure|other",
      "significance": "local|regional|global",
      "mentioned_locations": ["exact locations named in broadcast"],
      "mentioned_entities": ["people and organizations named"],
      "key_numbers": ["any statistics or figures mentioned"],
      "sentiment": "positive|neutral|negative",
      "confidence": 0.95
    }
  ],
  "extreme_weather_reported": false,
  "emergency_alerts": false,
  "emergency_description": null,
  "top_story": "Single most newsworthy item in one sentence, or null if no news",
  "language_of_broadcast": "English",
  "news_density": 0.4,
  "transcript_quality": "good|partial|poor"
}"""


async def analyze_transcript(transcript: dict, station: dict) -> dict[str, Any]:
    """Analyze a transcript and extract structured news.

    Args:
        transcript: Transcription payload.
        station: Station metadata.

    Returns:
        Structured analysis result.
    """
    for attempt, delay in enumerate([0, 2, 4, 8]):
        try:
            if delay:
                await asyncio.sleep(delay)
            resp = await asyncio.to_thread(
                client.messages.create,
                model="claude-sonnet-4-20250514",
                system=SYSTEM_PROMPT,
                max_tokens=2500,
                temperature=0,
                messages=[{"role": "user", "content": transcript["text"]}],
            )
            text = "".join(block.text for block in resp.content if getattr(block, "text", None))
            result = json.loads(text)
            break
        except RateLimitError:
            if attempt == 3:
                result = {"has_news": False, "headlines": [], "error": "api_failure"}
                break
        except Exception as exc:
            logger.warning("analysis failure", extra={"station": station.get("name"), "error": str(exc)})
            if attempt == 3:
                result = {"has_news": False, "headlines": [], "error": "parse_failure"}
                break
    result.update({
        "station_name": station["name"],
        "station_country": station["country"],
        "station_countrycode": station["countrycode"],
        "station_uuid": station["stationuuid"],
        "transcript_word_count": transcript["word_count"],
        "speech_ratio": transcript["speech_ratio"],
        "language_detected": transcript["language_detected"],
        "language_confidence": transcript["language_confidence"],
        "processed_at": datetime.utcnow().isoformat(),
    })
    return result


async def send_emergency_alert(summary: dict) -> None:
    """Send email alert for emergency stories when SMTP is configured.

    Args:
        summary: Analysis summary dictionary.
    """
    if not (config.ALERT_EMAIL and config.SMTP_HOST):
        return
    msg = EmailMessage()
    msg["Subject"] = f"[EMERGENCY ALERT] Global Radio Monitor — {summary.get('station_country', 'Unknown')}"
    msg["From"] = config.SMTP_USERNAME or "global-radio-monitor@localhost"
    msg["To"] = config.ALERT_EMAIL
    msg.set_content(
        f"Station: {summary.get('station_name')}\n"
        f"Country: {summary.get('station_country')}\n"
        f"Emergency: {summary.get('emergency_description')}\n"
        f"Top story: {summary.get('top_story')}\n"
    )

    def _send() -> None:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as smtp:
            smtp.starttls()
            if config.SMTP_USERNAME and config.SMTP_PASSWORD:
                smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
            smtp.send_message(msg)

    await asyncio.to_thread(_send)

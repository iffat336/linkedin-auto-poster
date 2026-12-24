"""Automated Cloud LinkedIn Research & Project Poster for Iffat Nazir.

Designed to run automatically on GitHub Actions even when your laptop is OFF.
- Rotates cleanly across verified topics & pillars in projects.json (zero repeats).
- Generates authentic, researcher-grade LinkedIn posts using Gemini (free tier),
  Anthropic Claude, or OpenAI.
- Publishes via the official LinkedIn API (w_member_social) and records history
  in post_history.json.
- Supports --dry-run for safe previewing without publishing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PROJECTS_PATH = ROOT / "projects.json"
HISTORY_PATH = ROOT / "post_history.json"
PREVIEW_PATH = ROOT / "last_preview_post.txt"
PREVIEW_IMAGE_PATH = ROOT / "last_preview_card.png"

BANNED_CLICHES = [
    "delve",
    "tapestry",
    "game-changer",
    "game changer",
    "revolutionize",
    "ever-evolving",
    "in today's fast-paced",
    "thrilled to announce",
    "humbled to",
    "excited to share that",
    "unleash",
    "synergy",
]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def pick_next_item(projects: dict, history: dict) -> tuple[dict, int]:
    """Select the next unposted (topic, angle_idx) while rotating pillars cleanly."""
    posted_keys = {f"{item['topic_id']}::{item['angle_idx']}" for item in history.get("posted", [])}
    last_pillar = history["posted"][-1]["pillar"] if history.get("posted") else None

    candidates: list[tuple[int, dict, int]] = []
    # Sweep angle_idx 0 across all topics first, then angle_idx 1, then 2
    max_angles = max(len(t["angles"]) for t in projects["topics"])
    for a_idx in range(max_angles):
        for t in projects["topics"]:
            if a_idx >= len(t["angles"]):
                continue
            key = f"{t['id']}::{a_idx}"
            if key not in posted_keys:
                penalty = 1 if t["pillar"] == last_pillar else 0
                candidates.append((penalty, t, a_idx))

    if not candidates:
        # All 27+ unique angles have been used -> start a fresh cycle cleanly
        print("All topic angles completed! Starting a fresh cycle.", flush=True)
        for t in projects["topics"]:
            penalty = 1 if t["pillar"] == last_pillar else 0
            candidates.append((penalty, t, 0))

    candidates.sort(key=lambda x: x[0])
    _, chosen_topic, chosen_angle_idx = candidates[0]
    return chosen_topic, chosen_angle_idx


def build_prompt(author: dict, topic: dict, angle_idx: int) -> str:
    angle = topic["angles"][angle_idx]
    facts_str = "\n".join(f"- {f}" for f in topic["facts"])
    link_instruction = (
        f"Include this exact link naturally at the end before hashtags: {topic['link']}"
        if topic.get("link")
        else "Do NOT invent any URL or link."
    )
    return f"""Write a concise, authentic LinkedIn post in first person for {author['name']} ({author['headline']}).

STRICT RULES:
1. Ground EVERY fact and number strictly in the verified information below. Never invent datasets, awards, papers, or numbers.
2. Write like a real plant scientist and agricultural AI researcher speaking to fellow researchers and engineers: direct, clear, reflective, and grounded.
3. NEVER use clichés or hype words (avoid: {', '.join(BANNED_CLICHES)}).
4. Length: 120 to 175 words total.
5. Structure:
   - Line 1: A sharp, concrete 1-sentence hook (no emojis spam; at most 0-1 subtle emoji in the entire post).
   - 2-3 short, scannable paragraphs (2-3 sentences each) sharing the real technical/scientific insight and exact numbers.
   - 1 brief closing question inviting thoughtful discussion from plant scientists or ML practitioners.
   - {link_instruction}
   - End with 3 to 4 focused hashtags (e.g., #PlantBreeding #AgriculturalAI #ComputerVision #FoodSecurity).
6. Output ONLY the final LinkedIn post text—no quotes, no markdown bold (**), no preamble.

VERIFIED PROJECT DETAILS:
- Pillar: {topic['pillar']}
- Topic: {topic['title']}
- Focus Angle: {angle}
- Key Facts:
{facts_str}
- Verified Metrics: {topic['metrics']}
"""


def _extract_gemini_text(data: dict) -> str:
    """Extract non-thought text cleanly from Gemini / Vertex REST responses."""
    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError(f"No candidates in Gemini response: {str(data)[:300]}")
    parts = candidates[0].get("content", {}).get("parts") or []
    texts = [p.get("text", "") for p in parts if p.get("text") and not p.get("thought")]
    if not texts:
        texts = [p.get("text", "") for p in parts if p.get("text")]
    result = "\n".join(texts).strip()
    if not result:
        raise ValueError(f"Empty text in Gemini response: {str(data)[:300]}")
    return result


def generate_with_gemini(prompt: str, api_key: str) -> str:
    """Call Gemini via either Google AI Studio (AIza...) or Vertex AI Express (AQ....)."""
    preferred = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    models = [preferred] + [m for m in ("gemini-2.5-flash", "gemini-2.0-flash") if m != preferred]

    if api_key.startswith("AQ."):
        base_urls = [
            "https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent",
            "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        ]
    else:
        base_urls = [
            "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            "https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent",
        ]

    errors: list[str] = []
    for base in base_urls:
        for model in models:
            url = base.format(model=model)
            try:
                resp = requests.post(
                    url,
                    params={"key": api_key},
                    json={
                        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.65, "maxOutputTokens": 1500},
                    },
                    timeout=45,
                )
                if resp.status_code == 200:
                    return _extract_gemini_text(resp.json())
                errors.append(f"{model}@{base.split('/')[2]} -> HTTP {resp.status_code}: {resp.text[:160]}")
            except Exception as exc:
                errors.append(f"{model}@{base.split('/')[2]} -> {exc}")

    raise RuntimeError("All Gemini endpoints failed: " + " | ".join(errors[:3]))


def generate_with_anthropic(prompt: str, api_key: str) -> str:
    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": model,
            "max_tokens": 600,
            "temperature": 0.65,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=45,
    )
    resp.raise_for_status()
    return resp.json()["content"][0]["text"].strip()


def generate_with_openai(prompt: str, api_key: str) -> str:
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.65,
            "max_tokens": 600,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=45,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def generate_offline_preview(topic: dict, angle_idx: int) -> str:
    """Verified researcher-voice fallback template (grounded strictly in projects.json)."""
    angle = topic["angles"][angle_idx]
    fact_line = " ".join(topic["facts"][:2])
    extra_fact = topic["facts"][2] if len(topic["facts"]) > 2 else ""
    link_block = f"\n\nCode & details: {topic['link']}" if topic.get("link") else ""
    tags_by_pillar = {
        "Agricultural Computer Vision": "#AgriculturalAI #ComputerVision #PlantPhenotyping #PrecisionAgriculture",
        "Plant Breeding & Seed Quality": "#PlantBreeding #SeedScience #CropGenetics #FoodSecurity",
        "Reproducible AI Engineering": "#AIEngineering #MachineLearning #ReproducibleResearch #OpenSource",
        "Research & Publications": "#PlantScience #AcademicResearch #AgriculturalAI #CropScience",
    }
    tags = tags_by_pillar.get(topic.get("pillar", ""), "#PlantBreeding #AgriculturalAI #CropScience #ReproducibleResearch")

    closers = [
        "How are you balancing biological interpretability with predictive accuracy in your own crop or AI projects?",
        "What field validation checks have made the biggest difference in your agricultural or bioinformatics workflows?",
        "I would love to hear how other plant scientists and ML engineers bridge controlled trials with real field conditions.",
    ]
    closer = closers[angle_idx % len(closers)]

    body = f"{fact_line}" + (f" {extra_fact}" if extra_fact else "")
    return (
        f"{angle}\n\n"
        f"{body}\n\n"
        f"Key result: {topic['metrics']}\n\n"
        f"In applied plant science, clean validation splits, realistic field baselines, and honest error analysis often matter more than model complexity.\n\n"
        f"{closer}{link_block}\n\n"
        f"{tags}"
    )


def clean_post_text(text: str) -> str:
    # Strip stray markdown bold/code wrappers that LinkedIn renders literally
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = text.strip().strip('"').strip("'")
    return text


def generate_post(author: dict, topic: dict, angle_idx: int, dry_run: bool) -> tuple[str, str]:
    prompt = build_prompt(author, topic, angle_idx)
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    providers: list[tuple[str, callable]] = []
    if gemini_key:
        providers.append(("gemini", lambda: generate_with_gemini(prompt, gemini_key)))
    if anthropic_key:
        providers.append(("anthropic", lambda: generate_with_anthropic(prompt, anthropic_key)))
    if openai_key:
        providers.append(("openai", lambda: generate_with_openai(prompt, openai_key)))

    for name, fn in providers:
        try:
            return clean_post_text(fn()), name
        except Exception as exc:
            print(f"[WARN] {name} writer failed ({exc}); trying fallback...", flush=True)

    return clean_post_text(generate_offline_preview(topic, angle_idx)), "verified-template-fallback"


def resolve_person_urn(access_token: str, person_urn: str) -> str:
    if person_urn:
        return person_urn if person_urn.startswith("urn:li:person:") else f"urn:li:person:{person_urn}"
    r = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    )
    if r.status_code == 200 and "sub" in r.json():
        return f"urn:li:person:{r.json()['sub']}"
    raise RuntimeError(f"Could not auto-resolve LINKEDIN_PERSON_URN (HTTP {r.status_code}).")


def escape_linkedin_little_text(text: str) -> str:
    """Escape reserved Little Text Format chars required by LinkedIn /rest/posts.

    Without backslash-escaping ()[]{}<>@|*_~\\ LinkedIn silently truncates
    the post at the first unescaped reserved character (even returning HTTP 201).
    URLs and standard #Hashtags are preserved cleanly.
    """
    reserved = re.compile(r"([\\|{}\[\]()<>@*_~])")
    # Preserve URLs (https://...) and standard hashtags (#Word)
    token_pattern = re.compile(r"(https?://[^\s)]+|#[A-Za-z][A-Za-z0-9_]*)", re.UNICODE)

    parts = token_pattern.split(text)
    escaped_parts: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            # Matched URL or #Hashtag -> keep intact
            escaped_parts.append(part)
        else:
            # Escape reserved Little Text chars + any stray non-hashtag '#'
            part = reserved.sub(r"\\\1", part)
            part = part.replace("#", r"\#")
            escaped_parts.append(part)
    return "".join(escaped_parts)


def prepare_post_image(topic: dict, angle_idx: int, author: dict) -> tuple[Path | None, str]:
    """Return (image_path, alt_text) using either a real research figure or an auto-generated card."""
    alt_text = f"{topic['title']} — {topic['pillar']} by {author.get('name', 'Iffat Nazir')}"
    rel_img = (topic.get("image") or "").strip()
    if rel_img and angle_idx == 0:
        candidate = ROOT / rel_img
        if candidate.exists():
            return candidate, alt_text

    try:
        from card_generator import generate_research_card

        out = generate_research_card(topic, angle_idx, author, PREVIEW_IMAGE_PATH)
        return out, alt_text
    except Exception as exc:
        print(f"[WARN] Visual card generation skipped ({exc}); continuing with text-only post.", flush=True)
        return None, ""


def upload_linkedin_image(
    image_path: Path,
    access_token: str,
    person_urn: str,
    li_version: str,
) -> str:
    """Upload a local PNG/JPG to LinkedIn Images API and return its urn:li:image URN."""
    init_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": li_version,
    }
    init_resp = requests.post(
        "https://api.linkedin.com/rest/images?action=initializeUpload",
        headers=init_headers,
        json={"initializeUploadRequest": {"owner": person_urn}},
        timeout=30,
    )
    init_resp.raise_for_status()
    val = init_resp.json()["value"]
    upload_url = val["uploadUrl"]
    image_urn = val["image"]

    suffix = image_path.suffix.lower()
    content_type = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
    put_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": content_type,
    }
    put_resp = requests.put(
        upload_url,
        headers=put_headers,
        data=image_path.read_bytes(),
        timeout=60,
    )
    put_resp.raise_for_status()
    return image_urn


def publish_to_linkedin(
    post_text: str,
    access_token: str,
    person_urn: str,
    image_path: Path | None = None,
    alt_text: str = "",
) -> tuple[str, bool]:
    """Publish a post (with optional research chart/card) to a personal LinkedIn profile."""
    person_urn = resolve_person_urn(access_token, person_urn)

    # Try modern /rest/posts API first (with Little Text Format escaping), fall back to /v2/ugcPosts
    li_version = os.getenv("LINKEDIN_API_VERSION", "202611")
    headers_rest = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": li_version,
    }

    image_urn: str | None = None
    if image_path and image_path.exists():
        try:
            image_urn = upload_linkedin_image(image_path, access_token, person_urn, li_version)
            print(f"[IMAGE] Uploaded visual asset: {image_path.name} -> {image_urn}", flush=True)
        except Exception as exc:
            print(f"[WARN] Image upload failed ({exc}); falling back to text-only post.", flush=True)
            image_urn = None

    payload_rest: dict = {
        "author": person_urn,
        "commentary": escape_linkedin_little_text(post_text),
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if image_urn:
        payload_rest["content"] = {
            "media": {
                "id": image_urn,
                "altText": (alt_text or "Research summary graphic")[:120],
            }
        }

    resp = requests.post(
        "https://api.linkedin.com/rest/posts",
        headers=headers_rest,
        json=payload_rest,
        timeout=30,
    )

    if resp.status_code == 401:
        raise RuntimeError(
            "LinkedIn returned 401 Unauthorized. Your 60-day LINKEDIN_ACCESS_TOKEN has likely "
            "expired—generate a fresh token in LinkedIn Developers and update your GitHub Secret."
        )

    if resp.status_code in (200, 201):
        return resp.headers.get("x-restli-id", "published-rest"), bool(image_urn)

    # Fallback to evergreen /v2/ugcPosts if /rest/posts returns version/format error
    headers_ugc = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    payload_ugc = {
        "author": person_urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": post_text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    resp2 = requests.post(
        "https://api.linkedin.com/v2/ugcPosts",
        headers=headers_ugc,
        json=payload_ugc,
        timeout=30,
    )
    if resp2.status_code in (200, 201):
        return resp2.headers.get("x-restli-id", resp2.json().get("id", "published-ugc")), False
    raise RuntimeError(
        f"LinkedIn API error (rest={resp.status_code}: {resp.text[:300]} | "
        f"ugc={resp2.status_code}: {resp2.text[:300]})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud LinkedIn Auto-Poster for Iffat Nazir")
    parser.add_argument("--dry-run", action="store_true", help="Generate and print post without publishing to LinkedIn")
    args = parser.parse_args()

    dry_run = args.dry_run or os.getenv("DRY_RUN", "").lower() in ("1", "true", "yes")

    projects = load_json(PROJECTS_PATH)
    history = load_json(HISTORY_PATH) if HISTORY_PATH.exists() else {"posted": []}

    topic, angle_idx = pick_next_item(projects, history)
    post_text, provider = generate_post(projects["author"], topic, angle_idx, dry_run=dry_run)
    image_path, alt_text = prepare_post_image(topic, angle_idx, projects["author"])

    print("=" * 72)
    print(f"Selected Topic : {topic['title']} (id={topic['id']}, angle={angle_idx})")
    print(f"Pillar         : {topic['pillar']}")
    print(f"Writer Engine  : {provider}")
    print(f"Visual Asset   : {image_path.name if image_path else 'none (text-only)'}")
    print(f"Word Count     : {len(post_text.split())} words | {len(post_text)} chars")
    print("=" * 72)
    print(post_text)
    print("=" * 72)

    PREVIEW_PATH.write_text(post_text + "\n", encoding="utf-8")

    if dry_run:
        print("\n[DRY RUN] Post was NOT published to LinkedIn and post_history.json was NOT modified.")
        return

    token = os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip()
    person_urn = os.getenv("LINKEDIN_PERSON_URN", "").strip()
    if not token:
        raise RuntimeError(
            "Missing LINKEDIN_ACCESS_TOKEN in environment / GitHub Secrets."
        )

    post_id, attached_image = publish_to_linkedin(
        post_text,
        token,
        person_urn,
        image_path=image_path,
        alt_text=alt_text,
    )
    print(f"\n[PUBLISHED] LinkedIn Post ID: {post_id} | Image Attached: {attached_image}")

    history.setdefault("posted", []).append({
        "date_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "topic_id": topic["id"],
        "angle_idx": angle_idx,
        "pillar": topic["pillar"],
        "provider": provider,
        "attached_image": attached_image,
        "linkedin_post_id": post_id,
        "preview": post_text[:140],
    })
    save_json(HISTORY_PATH, history)
    print("Updated post_history.json cleanly.")


if __name__ == "__main__":
    main()

# Instagram Content Automation (free-tier, approval-gated)

A self-hosted pipeline that researches a niche, writes a daily reel
script + caption + hashtags, generates a voiceover, finds stock
footage, assembles the video, builds a matching carousel/post, and
sends both to you on Telegram for a tap-to-approve review — **it never
posts to Instagram automatically**. You approve, then post it
yourself from your phone like normal. This keeps you off the Graph
API/Business-account requirements and out of Instagram automation
Terms-of-Service grey areas around auto-posting and bot-driven
engagement.

Everything used here is free-tier: Gemini API, edge-tts, Pexels/
Pixabay, Telegram Bot API, GitHub Actions (free scheduled compute),
pytrends, and anonymous read-only Instaloader for competitor research.

## How it fits together

```
GitHub Actions (daily cron, free)
        |
        v
  src/main.py  --orchestrates-->  trends.py + competitors.py (research)
        |                         llm.py (Gemini: topic/script/caption/hashtags)
        |                         tts.py (edge-tts voiceover)
        |                         stock.py (Pexels/Pixabay footage)
        |                         video.py (ffmpeg assembly + subtitles)
        |                         carousel.py (Pillow post images)
        v
  telegram_bot.py --sends draft + Approve/Reject buttons--> you on Telegram
        |
        v
  data/history.json (committed back to the repo each run, so state persists)
```

## 1. Get your free API keys (10-15 minutes, one-time)

| Service | What for | Where | Cost |
|---|---|---|---|
| Telegram Bot | Receiving drafts | Message **@BotFather** on Telegram -> `/newbot` -> copy the token | Free |
| Telegram chat id | Your numeric id | Message **@userinfobot** on Telegram, it replies with your id | Free |
| Gemini API key | Script/caption/hashtag writing | https://aistudio.google.com/apikey | Free tier |
| Pexels API key | Stock footage (primary) | https://www.pexels.com/api/ -> sign up | Free |
| Pixabay API key | Stock footage (fallback) | https://pixabay.com/api/docs/ -> sign up | Free |

## 2. Configure

Open `config.yaml` and:
- Review `niche`, `competitors`, `schedule`, `hashtags` — all editable.
- Either fill in the 5 keys directly in `config.yaml` **for local runs
  only**, or (recommended) leave the placeholders and add them as
  GitHub repo secrets instead (Settings -> Secrets and variables ->
  Actions -> New repository secret), using these exact names:
  `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GEMINI_API_KEY`,
  `PEXELS_API_KEY`, `PIXABAY_API_KEY`. Environment variables always
  override `config.yaml`, so this is safe to do even if you also test
  locally with real keys in the file (just don't commit real keys —
  `config.yaml` is tracked, so keep it placeholders in git and use a
  local `.env`-style export instead; see "Run locally" below).

Add at least one royalty-free `.mp3` to `assets/music/` if you want
background music under the voiceover (see `assets/music/README.md`
for free sources) — optional, the reel works without it.

## 3. Run it

### On GitHub Actions (recommended — free, no machine to keep on)
1. Push this repo to GitHub (can be a public repo for unlimited free
   Actions minutes, or private with the free monthly minutes quota).
2. Add the 5 secrets above.
3. The workflow `.github/workflows/daily-content.yml` runs daily at
   02:30 UTC (edit the `cron` line to change the time) and also
   supports a manual "Run workflow" button on the Actions tab.
4. Each run commits `data/history.json` back to the repo so topic/
   hashtag history and Telegram approvals persist across runs.

### Locally (for testing)
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
sudo apt-get install ffmpeg fonts-dejavu   # Debian/Ubuntu; use brew on macOS

export TELEGRAM_BOT_TOKEN=...
export TELEGRAM_CHAT_ID=...
export GEMINI_API_KEY=...
export PEXELS_API_KEY=...
export PIXABAY_API_KEY=...

python -m src.main
```

## 4. Daily flow once it's running

1. You get a Telegram message with today's reel (video + caption +
   hashtags) and today's post (carousel or single image), each with
   **Approve** / **Reject** buttons.
2. Tap one — this is just for your own tracking (logged to
   `history.json` on the *next* run, since GitHub Actions doesn't stay
   online to listen in real time).
3. If approved, download the file from Telegram and post it to
   Instagram yourself, written caption/hashtags included.
4. Every Sunday you also get a short weekly strategy note summarizing
   what got approved vs rejected and a suggestion for the week ahead.

## Content strategy baked in (from the research phase)

- **Niche**: personal finance / money tips — evergreen, high
  save-and-share behavior, doesn't require your face or voice (edge-tts
  reads the script).
- **Format mix**: reels rotate through mistake / how-to / trend-reaction
  / story angles; posts alternate carousel and single image — see
  `content_mix` in `config.yaml`.
- **Hashtags**: 3-5 per post, generated to skip dead/banned generic
  tags (`reels`, `viral`, `fyp`, ...) and lean mid-sized niche tags
  plus one consistent branded tag, per current hashtag-strategy
  guidance — **spot check each suggested tag's post count in the
  Instagram search bar before posting**; the script can't see live
  counts.
- **Posting username**: `thewealthnote` is the recommended pick from
  the brainstormed options (short, no numbers, reads as a finance
  brand); `savesmartdaily` and `wealthwithwhy` are the backups, all
  still in `config.yaml` under `niche.username_suggestions`.

## Honest limitations

- **No tool can promise virality.** Trend/competitor signals here
  improve topic relevance; they don't guarantee reach.
- **Competitor research is intentionally light and slow.** Anonymous
  Instagram scraping (no login) is rate-limited and can get temporarily
  blocked if run too often, so it only runs weekly by design — don't
  increase that frequency or add more accounts without expecting
  occasional failures (handled gracefully; the run just skips that
  step and continues).
- **Subtitle timing is "close enough," not broadcast-grade** — it's
  built from edge-tts's own word-boundary timestamps, grouped into
  ~4-word chunks; occasional drift is normal for a 30s clip.
- **This does not auto-post.** That's deliberate — auto-posting
  requires an Instagram Business/Creator account on the Graph API with
  its own approval process, and bot-driven posting carries real
  account-restriction risk. The Telegram approval step is the
  human-in-the-loop by design, not a missing feature.

## Troubleshooting

- **"Missing config value" error**: a key is still the `YOUR_...`
  placeholder — fill it in `config.yaml` or as an env var/secret.
- **ffmpeg errors**: make sure `ffmpeg` is actually installed and on
  PATH (`ffmpeg -version`); the GitHub Actions workflow installs it
  automatically via apt.
- **No stock clips found**: check your Pexels/Pixabay keys are valid
  and that the topic's keywords aren't too obscure to return portrait
  video results; the pipeline logs this to Telegram rather than
  crashing silently.
- **Instaloader failing / "please wait a few minutes"**: expected
  occasionally with anonymous access — it's rate-limiting, not a bug;
  the weekly competitor step just skips for that run.

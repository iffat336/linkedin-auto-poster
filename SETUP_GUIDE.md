# 3-Minute Cloud Setup Guide — LinkedIn Auto-Poster ($0/month, Works When Laptop Is OFF)

This agent runs on **GitHub's cloud servers** (GitHub Actions), so once you complete these 4 quick steps, it will write and publish authentic posts about your real Plant Breeding & Agricultural AI projects automatically — **even when your laptop is completely shut down**.

---

## Step 1: Create a Private GitHub Repository (1 minute)
1. Go to [github.com/new](https://github.com/new) (signed into `iffat336`).
2. Repository name: `linkedin-auto-poster`
3. Visibility: select **Private** (recommended, since it tracks your posting schedule).
4. Click **Create repository**, then push this folder from PowerShell:
   ```powershell
   cd "c:\Users\hp\OneDrive\Desktop\Universities_pitch\LinkedIn_Auto_Agent"
   git init
   git add .
   git commit -m "Initial LinkedIn cloud auto-poster"
   git branch -M main
   git remote add origin https://github.com/iffat336/linkedin-auto-poster.git
   git push -u origin main
   ```

---

## Step 2: Get Your 3 Free Keys (2 minutes)

### Key 1 — Free AI Writer Key (`GEMINI_API_KEY`)
1. Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
2. Click **Create API key** (free tier — no credit card required) and copy it.
   *(Prefer Claude or OpenAI instead? Just add `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` instead — the agent automatically detects whichever key you provide!)*

### Key 2 & 3 — LinkedIn OAuth Token (`LINKEDIN_ACCESS_TOKEN`) & Profile URN (`LINKEDIN_PERSON_URN`)
1. Open [linkedin.com/developers/apps](https://www.linkedin.com/developers/apps) and click your already-verified app (**Itrvix Daily Poster**).
2. Under **Products**, make sure both of these are added:
   - **Share on LinkedIn** (grants `w_member_social`)
   - **Sign In with LinkedIn using OpenID Connect** (grants `openid`, `profile`)
3. Open [LinkedIn OAuth 2.0 Token Generator](https://www.linkedin.com/developers/tools/oauth/token-generator), pick your app, check `openid`, `profile`, and `w_member_social`, and click **Request access token**. Copy the token!
4. To get your exact `LINKEDIN_PERSON_URN`, run this 1-line check locally:
   ```powershell
   $env:LINKEDIN_ACCESS_TOKEN = "PASTE_YOUR_TOKEN_HERE"
   python src/get_linkedin_urn.py
   ```
   It prints: `LINKEDIN_PERSON_URN: urn:li:person:XXXXXXXXXX`

---

## Step 3: Add the 3 Secrets in GitHub (30 seconds)
1. In your GitHub repo (`github.com/iffat336/linkedin-auto-poster`), click **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
2. Add these 3 secrets:
   - `GEMINI_API_KEY` *(or `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`)*
   - `LINKEDIN_ACCESS_TOKEN`
   - `LINKEDIN_PERSON_URN` *(e.g. `urn:li:person:XXXXXXXXXX`)*

---

## Step 4: Test Once with Dry Run, Then Let It Run Automatically!
1. Click the **Actions** tab in your GitHub repo → **LinkedIn Cloud Auto-Poster** → **Run workflow**.
2. Keep `dry_run = true` and click **Run workflow** to inspect a real generated post in the logs without publishing.
3. Once you love the style, you can either run once with `dry_run = false` OR simply close your laptop — it will now post automatically every **Mon / Wed / Fri at 10:00 AM Pakistan Time**!

### Helpful Tips
- **Switch to Daily:** In `.github/workflows/linkedin_poster.yml`, change `'0 5 * * 1,3,5'` to `'0 5 * * *'`.
- **Add New Projects Anytime:** Just add a new entry to `projects.json` (for example, once you start your UPV Valencia stay in April 2027!).
- **60-Day Token Refresh:** Standard LinkedIn OAuth tokens expire after 60 days. When that happens, GitHub Actions will email you a clear alert — simply generate a fresh token in Step 2 and paste it into the `LINKEDIN_ACCESS_TOKEN` secret!

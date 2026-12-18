"""One-step helper to fetch your exact LINKEDIN_PERSON_URN from your OAuth access token.

Usage:
    set LINKEDIN_ACCESS_TOKEN=your_token_here
    python src/get_linkedin_urn.py
"""

from __future__ import annotations

import os
import sys
import requests


def main() -> None:
    token = os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip()
    if not token:
        print("Error: Set LINKEDIN_ACCESS_TOKEN first, then re-run this script.")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    # Try OpenID Connect /v2/userinfo first (standard for apps with 'Sign In with LinkedIn using OpenID Connect')
    r = requests.get("https://api.linkedin.com/v2/userinfo", headers=headers, timeout=20)
    if r.status_code == 200 and "sub" in r.json():
        data = r.json()
        print("Found via OpenID Connect /v2/userinfo:")
        print(f"  Name               : {data.get('name')}")
        print(f"  LINKEDIN_PERSON_URN: urn:li:person:{data['sub']}")
        return

    # Fallback to legacy /v2/me
    r2 = requests.get("https://api.linkedin.com/v2/me", headers=headers, timeout=20)
    if r2.status_code == 200 and "id" in r2.json():
        data = r2.json()
        print("Found via /v2/me:")
        print(f"  LINKEDIN_PERSON_URN: urn:li:person:{data['id']}")
        return

    print(f"Could not fetch URN. /v2/userinfo={r.status_code} ({r.text[:200]}) | /v2/me={r2.status_code} ({r2.text[:200]})")
    print("Make sure your LinkedIn token includes 'openid', 'profile', and 'w_member_social' scopes.")
    sys.exit(1)


if __name__ == "__main__":
    main()

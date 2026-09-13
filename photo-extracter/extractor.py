#!/usr/bin/env python3
"""
GIF Extractor — Download GIFs from Reddit or any webpage.

Two modes:
  reddit  — Extract GIFs from Reddit subreddits (requires free API credentials)
  scrape  — Scrape GIFs/WebM/MP4 from any webpage URL (no auth needed)

Usage:
    python3 extractor.py scrape "https://giphy.com/explore/funny"
    python3 extractor.py scrape "https://example.com/gifs" -o my_gifs
    python3 extractor.py scrape "https://tenor.com/search/cats" --dry-run
    python3 extractor.py reddit -s gifs -n 10
    python3 extractor.py reddit --url "https://reddit.com/r/gifs/comments/..."
"""

import argparse
import base64
import json
import os
import re
import ssl
import sys
import time
import html as html_mod
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlencode, urljoin


# ── SSL Context ──
try:
    _SSL_CTX = ssl.create_default_context()
    _test_req = Request("https://www.google.com/robots.txt", headers={
        "User-Agent": "Mozilla/5.0"
    })
    urlopen(_test_req, timeout=5, context=_SSL_CTX).close()
except Exception:
    _SSL_CTX = ssl._create_unverified_context()


BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
REDDIT_UA = "RedditGifExtractor/1.0 by PythonScript"
MEDIA_EXTENSIONS = (".gif", ".gifv", ".mp4", ".webm", ".webp")


# ══════════════════════════════════════════════════════════════════════
# Network helpers
# ══════════════════════════════════════════════════════════════════════

def _request(url, headers=None, data=None, timeout=15, user_agent=None):
    """Make an HTTP request and return the response body as bytes."""
    hdrs = {"User-Agent": user_agent or BROWSER_UA}
    if headers:
        hdrs.update(headers)
    req = Request(url, headers=hdrs, data=data)
    with urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        return resp.read()


def fetch_json(url, headers=None, user_agent=None):
    """Fetch JSON from a URL."""
    try:
        body = _request(url, headers=headers, user_agent=user_agent)
        return json.loads(body.decode("utf-8"))
    except HTTPError as e:
        if e.code == 429:
            print("  ⚠ Rate limited. Waiting 10 seconds...")
            time.sleep(10)
            return fetch_json(url, headers=headers, user_agent=user_agent)
        print(f"  ✗ HTTP error {e.code}: {e.reason}")
        return None
    except URLError as e:
        print(f"  ✗ Connection error: {e.reason}")
        return None


def fetch_html(url):
    """Fetch HTML content from a URL using browser-like headers."""
    headers = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    try:
        body = _request(url, headers=headers)
        # Try utf-8 first, fall back to latin-1
        try:
            return body.decode("utf-8")
        except UnicodeDecodeError:
            return body.decode("latin-1")
    except HTTPError as e:
        print(f"  ✗ HTTP error {e.code}: {e.reason}")
        return None
    except URLError as e:
        print(f"  ✗ Connection error: {e.reason}")
        return None


def download_file(url, filepath, headers=None):
    """Download a file from a URL to the given filepath."""
    try:
        data = _request(url, headers=headers, timeout=30)
        with open(filepath, "wb") as f:
            f.write(data)
        return len(data)
    except (HTTPError, URLError) as e:
        print(f"  ✗ Download failed: {e}")
        return 0


# ══════════════════════════════════════════════════════════════════════
# Shared utilities
# ══════════════════════════════════════════════════════════════════════

def sanitize_filename(name, max_len=80):
    """Create a safe filename from a string."""
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", "_", name.strip())
    name = re.sub(r"_+", "_", name)
    if len(name) > max_len:
        name = name[:max_len]
    return name


def format_size(num_bytes):
    """Format bytes into human-readable size."""
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def print_separator(char="─", width=70):
    print(char * width)


def download_media_list(media_urls, out_dir, dry_run=False):
    """
    Download a list of (url, filename) tuples. Shared by both modes.
    Returns (found, downloaded, skipped, total_bytes).
    """
    found = len(media_urls)
    downloaded = 0
    skipped = 0
    total_bytes = 0

    for i, (media_url, filename) in enumerate(media_urls, 1):
        if dry_run:
            print(f"  [{i}] {filename[:55]}")
            print(f"       → {media_url}")
            print()
            continue

        filepath = os.path.join(out_dir, filename)

        if os.path.exists(filepath):
            skipped += 1
            print(f"  [{i}] ⏭ Already exists: {filename[:55]}")
            continue

        print(f"  [{i}] ↓ {filename[:55]}...")
        size = download_file(media_url, filepath)

        if size > 0:
            downloaded += 1
            total_bytes += size
            print(f"       ✓ Saved ({format_size(size)})")
        else:
            if os.path.exists(filepath):
                os.remove(filepath)

        time.sleep(0.5)

    return found, downloaded, skipped, total_bytes


def print_summary(scanned, found, downloaded, skipped, total_bytes, out_dir, dry_run):
    """Print a summary block."""
    print()
    print_separator("═")
    print("  Summary")
    print_separator("═")
    if scanned is not None:
        print(f"  Items scanned:   {scanned}")
    print(f"  Media found:     {found}")
    if not dry_run:
        print(f"  Downloaded:      {downloaded}")
        if skipped:
            print(f"  Skipped (exist): {skipped}")
        print(f"  Total size:      {format_size(total_bytes)}")
        print(f"  Saved to:        {out_dir}")
    print()


# ══════════════════════════════════════════════════════════════════════
# Mode: Scrape — extract GIFs from any webpage
# ══════════════════════════════════════════════════════════════════════

def extract_media_urls_from_html(html_text, base_url):
    """
    Parse HTML and extract all GIF / MP4 / WebM / WebP URLs.

    Scans:
    - <img src="..."> and data-src / data-original attributes
    - <video src="..."> and <video poster="...">
    - <source src="...">
    - <a href="..."> linking to media files
    - <meta content="..."> (og:image, og:video, twitter:image)
    - Inline URLs in CSS background-image / JS strings
    - JSON-LD and data attributes containing media URLs
    """
    found = set()

    # ── Helper to normalize and filter URLs ──
    def add_url(raw_url):
        if not raw_url:
            return
        raw_url = raw_url.strip()
        raw_url = html_mod.unescape(raw_url)
        # Resolve relative URLs
        absolute = urljoin(base_url, raw_url)
        parsed = urlparse(absolute)
        path_lower = parsed.path.lower()
        # Strip query params for extension check
        if any(path_lower.endswith(ext) for ext in MEDIA_EXTENSIONS):
            found.add(absolute)
        # Also catch URLs with format params like ?format=gif
        if "format=gif" in absolute.lower() or "format=mp4" in absolute.lower():
            found.add(absolute)

    # ── 1. <img> tags: src, data-src, data-original, data-lazy ──
    for attr in ("src", "data-src", "data-original", "data-lazy", "data-gif", "data-source"):
        for match in re.finditer(
            rf'<img\b[^>]*?\b{attr}\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
        ):
            add_url(match.group(1))

    # ── 2. <video> tags: src and poster ──
    for match in re.finditer(
        r'<video\b[^>]*?\bsrc\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
    ):
        add_url(match.group(1))
    for match in re.finditer(
        r'<video\b[^>]*?\bposter\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
    ):
        add_url(match.group(1))

    # ── 3. <source> tags ──
    for match in re.finditer(
        r'<source\b[^>]*?\bsrc\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
    ):
        add_url(match.group(1))

    # ── 4. <a> tags linking to media ──
    for match in re.finditer(
        r'<a\b[^>]*?\bhref\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
    ):
        add_url(match.group(1))

    # ── 5. <meta> og:image, og:video, twitter:image ──
    for match in re.finditer(
        r'<meta\b[^>]*?content\s*=\s*["\']([^"\']+)["\']', html_text, re.IGNORECASE
    ):
        add_url(match.group(1))

    # ── 6. CSS background-image: url(...) ──
    for match in re.finditer(r'url\(\s*["\']?([^"\')\s]+)["\']?\s*\)', html_text):
        add_url(match.group(1))

    # ── 7. Bare URLs in scripts / JSON matching media extensions ──
    url_pattern = r'https?://[^\s"\'<>\)\]\\]+'
    for match in re.finditer(url_pattern, html_text):
        candidate = match.group(0)
        parsed = urlparse(candidate)
        path_lower = parsed.path.lower()
        if any(path_lower.endswith(ext) for ext in MEDIA_EXTENSIONS):
            # Clean trailing punctuation that might have been captured
            candidate = re.sub(r'[,;:]+$', '', candidate)
            found.add(candidate)

    return sorted(found)


def url_to_filename(media_url):
    """Derive a filename from a media URL."""
    parsed = urlparse(media_url)
    path = parsed.path.rstrip("/")
    basename = os.path.basename(path)
    if not basename:
        basename = "media"
    # Ensure it has an extension
    _, ext = os.path.splitext(basename)
    if not ext:
        basename += ".gif"
    # Handle .gifv → .mp4
    if basename.endswith(".gifv"):
        basename = basename[:-5] + ".mp4"
    return sanitize_filename(basename)


def run_scrape(args):
    """Scrape mode: extract GIFs from any webpage."""
    page_url = args.page_url

    # ── Output directory ──
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if args.output:
        out_dir = os.path.abspath(args.output)
    else:
        domain = urlparse(page_url).netloc.replace("www.", "")
        safe_domain = sanitize_filename(domain, max_len=40)
        out_dir = os.path.join(script_dir, "downloads", safe_domain)

    if not args.dry_run:
        os.makedirs(out_dir, exist_ok=True)

    # ── Banner ──
    print()
    print("═" * 70)
    print("  GIF Extractor — Scrape Mode")
    print("═" * 70)
    print(f"\n  URL:     {page_url}")
    print(f"  Output:  {out_dir}")

    # ── Fetch page ──
    print("\n  Fetching page...")
    html_text = fetch_html(page_url)
    if not html_text:
        print("  ✗ Could not fetch the page.")
        sys.exit(1)

    print(f"  ✓ Received {format_size(len(html_text.encode()))} of HTML")

    # ── Extract media URLs ──
    print("  Scanning for GIF / MP4 / WebM / WebP...")
    media_urls = extract_media_urls_from_html(html_text, page_url)

    if not media_urls:
        print("\n  ✗ No GIF/MP4/WebM media found on this page.")
        print("    Tip: Some sites load content via JavaScript. Try inspecting")
        print("    the page source for direct media URLs.")
        sys.exit(0)

    # Build (url, filename) pairs, dedup filenames
    used_names = set()
    download_list = []
    for url in media_urls:
        fname = url_to_filename(url)
        # Handle duplicate filenames
        if fname in used_names:
            base, ext = os.path.splitext(fname)
            counter = 2
            while f"{base}_{counter}{ext}" in used_names:
                counter += 1
            fname = f"{base}_{counter}{ext}"
        used_names.add(fname)
        download_list.append((url, fname))

    print(f"\n  Found {len(download_list)} media file(s):")
    print_separator()

    found, downloaded, skipped, total_bytes = download_media_list(
        download_list, out_dir, dry_run=args.dry_run
    )

    print_summary(None, found, downloaded, skipped, total_bytes, out_dir, args.dry_run)


# ══════════════════════════════════════════════════════════════════════
# Mode: Reddit — extract GIFs from Reddit
# ══════════════════════════════════════════════════════════════════════

class RedditAuth:
    """Handles Reddit OAuth2 app-only authentication."""

    TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
    API_BASE = "https://oauth.reddit.com"

    def __init__(self, client_id, client_secret):
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = None

    def authenticate(self):
        """Get an app-only OAuth2 token."""
        credentials = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode()
        ).decode()

        headers = {
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = urlencode({"grant_type": "client_credentials"}).encode()

        try:
            body = _request(self.TOKEN_URL, headers=headers, data=data, user_agent=REDDIT_UA)
            resp = json.loads(body.decode("utf-8"))
            self.access_token = resp.get("access_token")
            if not self.access_token:
                print(f"  ✗ Auth failed: {resp}")
                return False
            return True
        except (HTTPError, URLError) as e:
            print(f"  ✗ Auth failed: {e}")
            return False

    def api_headers(self):
        """Return headers for authenticated API requests."""
        return {
            "Authorization": f"Bearer {self.access_token}",
            "User-Agent": REDDIT_UA,
        }

    def fetch_subreddit(self, subreddit, sort="hot", limit=25, time_filter="week", after=None):
        """Fetch posts from a subreddit via the OAuth API."""
        params = {"limit": min(limit, 100), "raw_json": 1}
        if time_filter and sort in ("top", "controversial"):
            params["t"] = time_filter
        if after:
            params["after"] = after

        url = f"{self.API_BASE}/r/{subreddit}/{sort}?{urlencode(params)}"
        data = fetch_json(url, headers=self.api_headers(), user_agent=REDDIT_UA)

        if not data or "data" not in data:
            return [], None

        posts = []
        for child in data["data"].get("children", []):
            if child.get("kind") == "t3":
                posts.append(child["data"])

        after_token = data["data"].get("after")
        return posts, after_token

    def fetch_post(self, post_url):
        """Fetch a single post by its Reddit URL."""
        parsed = urlparse(post_url)
        path = parsed.path.rstrip("/")

        url = f"{self.API_BASE}{path}?raw_json=1"
        data = fetch_json(url, headers=self.api_headers(), user_agent=REDDIT_UA)

        if not data or not isinstance(data, list) or len(data) == 0:
            return []

        posts = []
        for child in data[0].get("data", {}).get("children", []):
            if child.get("kind") == "t3":
                posts.append(child["data"])
        return posts


def extract_gif_url(post_data):
    """Extract the best GIF/animated URL from a Reddit post's JSON data."""
    url = post_data.get("url", "") or ""
    domain = post_data.get("domain", "") or ""

    parsed = urlparse(url)
    path_lower = parsed.path.lower()

    if path_lower.endswith(".gif"):
        return url, "gif"
    if path_lower.endswith(".gifv"):
        return url.replace(".gifv", ".mp4"), "mp4"
    if path_lower.endswith(".mp4"):
        return url, "mp4"
    if path_lower.endswith(".webm"):
        return url, "webm"

    # Reddit preview variants
    preview = post_data.get("preview")
    if preview and "images" in preview:
        images = preview["images"]
        if images:
            variants = images[0].get("variants", {})
            if "mp4" in variants:
                mp4_url = variants["mp4"].get("source", {}).get("url", "")
                if mp4_url:
                    return html_mod.unescape(mp4_url), "mp4"
            if "gif" in variants:
                gif_url = variants["gif"].get("source", {}).get("url", "")
                if gif_url:
                    return html_mod.unescape(gif_url), "gif"

    # Reddit-hosted video
    if post_data.get("is_video") and "media" in post_data:
        media = post_data.get("media") or {}
        reddit_video = media.get("reddit_video", {})
        fallback = reddit_video.get("fallback_url", "")
        if fallback:
            return html_mod.unescape(fallback), "mp4"

    # Giphy
    if "giphy.com" in domain:
        giphy_id = url.rstrip("/").split("-")[-1] if "-" in url else url.rstrip("/").split("/")[-1]
        if giphy_id:
            return f"https://media.giphy.com/media/{giphy_id}/giphy.gif", "gif"

    # Imgur
    if "imgur.com" in domain and not path_lower.endswith((".jpg", ".png")):
        imgur_id = parsed.path.strip("/").split("/")[-1]
        if imgur_id and "gallery" not in parsed.path and "a/" not in parsed.path:
            return f"https://i.imgur.com/{imgur_id}.mp4", "mp4"

    return None, None


def run_reddit(args):
    """Reddit mode: extract GIFs from Reddit."""
    # ── Check credentials ──
    client_id = os.environ.get("REDDIT_CLIENT_ID", "")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")

    if not client_id or not client_secret:
        print()
        print("═" * 70)
        print("  Reddit GIF Extractor — Setup Required")
        print("═" * 70)
        print()
        print("  Reddit requires API credentials (free) for data access.")
        print()
        print("  Quick setup:")
        print("    1. Go to https://www.reddit.com/prefs/apps")
        print('    2. Click "create another app..."')
        print('    3. Select "script", name it anything, redirect URI = http://localhost')
        print("    4. Copy client_id (under app name) and client_secret")
        print("    5. Set environment variables:")
        print()
        print('       export REDDIT_CLIENT_ID="your_client_id"')
        print('       export REDDIT_CLIENT_SECRET="your_client_secret"')
        print()
        sys.exit(1)

    # ── Output directory ──
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if args.output:
        out_dir = os.path.abspath(args.output)
    else:
        out_dir = os.path.join(script_dir, "downloads", args.subreddit)

    if not args.dry_run:
        os.makedirs(out_dir, exist_ok=True)

    # ── Banner ──
    print()
    print("═" * 70)
    print("  GIF Extractor — Reddit Mode")
    print("═" * 70)

    # ── Authenticate ──
    print("\n  Authenticating with Reddit API...")
    auth = RedditAuth(client_id, client_secret)
    if not auth.authenticate():
        print("  ✗ Failed to authenticate. Check your credentials.")
        sys.exit(1)
    print("  ✓ Authenticated successfully")

    # ── Fetch posts ──
    if args.url:
        print(f"\n  Fetching post: {args.url}")
        posts = auth.fetch_post(args.url)
    else:
        print(f"\n  Subreddit:  r/{args.subreddit}")
        print(f"  Sort:       {args.sort}")
        print(f"  Scanning:   {args.number} post(s)")
        print(f"  Output:     {out_dir}")

        posts = []
        remaining = args.number
        after = None
        while remaining > 0:
            batch, after = auth.fetch_subreddit(
                args.subreddit,
                sort=args.sort,
                limit=min(remaining, 100),
                time_filter=args.time,
                after=after,
            )
            if not batch:
                break
            posts.extend(batch)
            remaining -= len(batch)
            if not after:
                break
            time.sleep(1)

    if not posts:
        print("\n  ✗ No posts found. Check the subreddit name or URL.")
        sys.exit(1)

    print(f"\n  Fetched {len(posts)} post(s). Scanning for GIFs...")
    print_separator()

    # ── Extract and build download list ──
    download_list = []
    for post in posts:
        title = post.get("title", "untitled")
        gif_url, ext = extract_gif_url(post)
        if gif_url:
            safe_title = sanitize_filename(title)
            filename = f"{safe_title}.{ext}"
            download_list.append((gif_url, filename))

    if not download_list:
        print("  No GIFs found in these posts.")
        print_summary(len(posts), 0, 0, 0, 0, out_dir, args.dry_run)
        return

    found, downloaded, skipped, total_bytes = download_media_list(
        download_list, out_dir, dry_run=args.dry_run
    )

    print_summary(len(posts), found, downloaded, skipped, total_bytes, out_dir, args.dry_run)


# ══════════════════════════════════════════════════════════════════════
# CLI entry point
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Extract and download GIFs from Reddit or any webpage.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="mode", help="Extraction mode")

    # ── scrape subcommand ──
    scrape_parser = subparsers.add_parser(
        "scrape",
        help="Scrape GIFs/MP4/WebM from any webpage",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "https://giphy.com/explore/funny"
  %(prog)s "https://example.com/gallery" -o my_gifs
  %(prog)s "https://tenor.com/search/cats" --dry-run
        """,
    )
    scrape_parser.add_argument("page_url", help="URL of the webpage to scrape")
    scrape_parser.add_argument("-o", "--output", default=None, help="Output directory")
    scrape_parser.add_argument("--dry-run", action="store_true", help="List URLs without downloading")

    # ── reddit subcommand ──
    reddit_parser = subparsers.add_parser(
        "reddit",
        help="Extract GIFs from Reddit (requires API credentials)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s -s gifs -n 10
  %(prog)s -s reactiongifs --sort top
  %(prog)s --url "https://reddit.com/r/gifs/comments/abc123/cool_gif/"

Environment variables:
  REDDIT_CLIENT_ID       Your Reddit app client ID
  REDDIT_CLIENT_SECRET   Your Reddit app client secret
        """,
    )
    reddit_parser.add_argument("-s", "--subreddit", default="gifs", help="Subreddit (default: gifs)")
    reddit_parser.add_argument("-n", "--number", type=int, default=10, help="Posts to scan (default: 10)")
    reddit_parser.add_argument("--sort", choices=["hot", "new", "top", "rising"], default="hot")
    reddit_parser.add_argument("--time", choices=["hour", "day", "week", "month", "year", "all"], default="week")
    reddit_parser.add_argument("-o", "--output", default=None, help="Output directory")
    reddit_parser.add_argument("--url", default=None, help="Specific Reddit post URL")
    reddit_parser.add_argument("--dry-run", action="store_true", help="List URLs without downloading")

    args = parser.parse_args()

    if args.mode == "scrape":
        run_scrape(args)
    elif args.mode == "reddit":
        run_reddit(args)
    else:
        parser.print_help()
        print()
        print("  Choose a mode: 'scrape' for any webpage, 'reddit' for Reddit.")
        print()
        print("  Quick examples:")
        print('    python3 extractor.py scrape "https://giphy.com/explore/funny"')
        print("    python3 extractor.py reddit -s gifs -n 10")
        print()


if __name__ == "__main__":
    main()

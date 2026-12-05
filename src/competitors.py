"""
Public-data-only competitor analysis using Instaloader, WITHOUT logging
into any Instagram account. Anonymous access is rate-limited by
Instagram and can be blocked if run too often — this module is built
to run sparingly (e.g. once a week from main.py) and to fail quietly
rather than retry aggressively, to keep risk low.

This deliberately does NOT scrape private data, does NOT follow/like/
comment, and does NOT use your own Instagram login.
"""

import time
import instaloader


def fetch_competitor_notes(usernames: list, max_posts: int = 6) -> str:
    L = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        quiet=True,
    )

    lines = []
    for username in usernames:
        try:
            profile = instaloader.Profile.from_username(L.context, username)
            lines.append(
                f"@{username}: {profile.followers} followers, "
                f"{profile.mediacount} total posts."
            )
            posts = []
            for i, post in enumerate(profile.get_posts()):
                if i >= max_posts:
                    break
                posts.append(post)
            if posts:
                avg_likes = sum(p.likes for p in posts) / len(posts)
                avg_comments = sum(p.comments for p in posts) / len(posts)
                top = max(posts, key=lambda p: p.likes)
                lines.append(
                    f"  Last {len(posts)} posts: avg {avg_likes:.0f} likes, "
                    f"{avg_comments:.0f} comments. "
                    f"Top post type: {'video/reel' if top.is_video else 'image/carousel'}, "
                    f"caption starts: \"{(top.caption or '')[:60].strip()}...\""
                )
            time.sleep(8)  # be slow and polite to avoid rate limiting
        except Exception as e:
            lines.append(f"@{username}: could not fetch ({e})")
            time.sleep(5)
            continue

    return "\n".join(lines)

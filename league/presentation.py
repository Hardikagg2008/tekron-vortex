"""Public content and sharing metadata, without private URLs or query parameters."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.templatetags.static import static

from .organizer import authorized
from .seo import build_json_ld, page_description


def share_meta(request):
    public = request.path in {
        "/",
        "/about",
        "/contact",
        "/matches",
        "/privacy",
        "/rules",
        "/schedule",
        "/tournament",
    } or request.path.startswith("/tournament/")
    origin = settings.PUBLIC_URL
    if not origin.startswith("https://"):
        origin = request.build_absolute_uri("/").rstrip("/")
    share_url = origin + (request.path if public else "/")
    share_image = origin + static("league/tekron-preview.jpg")
    seo_title = getattr(request, "_seo_title", "")
    json_ld = ""
    if public:
        json_ld = build_json_ld(
            request.path, seo_title, origin, share_url, share_image, published_content()
        )
    return {
        "organizer_session": authorized(request),
        "public_page": public,
        "arena_page": public
        or request.path == "/dashboard"
        or request.path.startswith("/register"),
        "share_url": share_url,
        "share_image": share_image,
        "meta_description": page_description(request.path, seo_title),
        "json_ld": json_ld,
    }


def published_content():
    data = json.loads(Path(__file__).with_name("public_content.json").read_text(encoding="utf-8"))
    for section in ("community", "highlights", "sponsors"):
        approved = []
        for entry in data.get(section, []):
            if not isinstance(entry, dict) or not entry.get("name"):
                continue
            item = entry.copy()
            url = item.get("url", "")
            try:
                if not (
                    isinstance(url, str) and url.startswith("https://") and urlsplit(url).hostname
                ):
                    item.pop("url", None)
            except ValueError:
                item.pop("url", None)
            for key in ("image", "logo"):
                filename = item.pop(key, None)
                if not isinstance(filename, str) or not filename or Path(filename).name != filename:
                    continue
                asset = Path("league/media") / filename
                if (
                    asset.suffix.lower() in {".jpg", ".jpeg", ".webp", ".avif", ".png", ".svg"}
                    and (Path(__file__).parent / "static" / asset).is_file()
                ):
                    item[key] = asset.as_posix()
            if item.get("url") or (section == "highlights" and item.get("image")):
                approved.append(item)
        data[section] = approved
    return data

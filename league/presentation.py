"""Public sharing metadata, without private URLs or query parameters."""
from django.conf import settings
from django.templatetags.static import static


def share_meta(request):
    public = request.path in {
        "/", "/about", "/contact", "/matches", "/rules", "/schedule", "/tournament",
    } or request.path.startswith("/tournament/")
    origin = settings.PUBLIC_URL
    if not origin.startswith("https://"):
        origin = request.build_absolute_uri("/").rstrip("/")
    return {
        "public_page": public,
        "arena_page": public or request.path == "/dashboard" or request.path.startswith(("/register", "/invite/")),
        "share_url": origin + (request.path if public else "/"),
        "share_image": origin + static("league/tekron-preview.jpg"),
    }

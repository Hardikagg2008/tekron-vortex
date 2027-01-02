"""SEO and AEO (Answer Engine Optimization) endpoints and structured data."""

import json
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_GET

SITE_NAME = "TEKRON 3.0 · Vortex Club"
DEFAULT_DESCRIPTION = (
    "Free entry for BGMI, Free Fire and Real Cricket at TEKRON 3.0. "
    "Join Vortex Club at Newton School of Technology, Ajeenkya DY Patil University, Pune, "
    "29–31 January 2027. Sponsored by KRAFTON."
)
PAGE_DESCRIPTIONS = {
    "/": DEFAULT_DESCRIPTION,
    "/tournament": (
        "Compare BGMI, Free Fire and Real Cricket tournaments at TEKRON 3.0 (29–31 January 2027, "
        "Pune). Free entry, formats, remaining slots and registration status."
    ),
    "/matches": (
        "Live Match Centre for TEKRON 3.0 — published fixtures, results, standings and official "
        "notices for BGMI, Free Fire and Real Cricket."
    ),
    "/schedule": (
        "Full festival schedule in IST for TEKRON 3.0 esports tournaments at Ajeenkya DY Patil "
        "University, Pune, 29–31 January 2027."
    ),
    "/rules": (
        "Official tournament rules for TEKRON 3.0: squad sizes, UID eligibility, mobile/tablet-only "
        "device policy, fair play and format details."
    ),
    "/about": (
        "About TEKRON 3.0, the annual esports festival by Vortex Club at Newton School of "
        "Technology, Ajeenkya DY Patil University, Pune, sponsored by KRAFTON."
    ),
    "/contact": (
        "Contact the Vortex Club tournament coordinators for TEKRON 3.0 player support, rules "
        "questions and event assistance."
    ),
    "/privacy": (
        "Privacy policy explaining how Vortex Club collects, protects and deletes TEKRON 3.0 "
        "registration details."
    ),
}
PUBLIC_PATHS = (
    "/",
    "/tournament",
    "/matches",
    "/schedule",
    "/rules",
    "/about",
    "/contact",
    "/privacy",
)
HOME_FAQS = (
    (
        "What do I need to register for TEKRON 3.0?",
        "Enter your name, email, phone number, in-game name and UID. For BGMI and Free Fire, "
        "the captain enters the team name and these details for each player. No account is "
        "required. A UID can only appear once per tournament.",
    ),
    (
        "How many players can join each game?",
        "Real Cricket is an individual event. BGMI and Free Fire squads have four starters, "
        "including the captain, and one optional substitute.",
    ),
    (
        "Where can I find the TEKRON 3.0 rules and scoring?",
        "Check your event details page for tournament-specific rules and scoring updates, or "
        "visit the general rules page.",
    ),
    (
        "How do I confirm my tournament slot?",
        "Save the registration ID shown after submission. If you lose it, use the lookup page "
        "to find your registration and follow the match centre for updates.",
    ),
)


def _origin(request):
    origin = settings.PUBLIC_URL
    if not origin.startswith("https://"):
        origin = request.build_absolute_uri("/").rstrip("/")
    return origin


def _safe_json_ld(data):
    # Escape characters that could prematurely close a <script> block.
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def page_description(path, title=""):
    if path in PAGE_DESCRIPTIONS:
        return PAGE_DESCRIPTIONS[path]
    if path.startswith("/tournament/") and title:
        return (
            f"Official details, format, rules, prize pool and free registration status for "
            f"{title} at TEKRON 3.0 (29–31 January 2027, Pune)."
        )
    return DEFAULT_DESCRIPTION


def build_json_ld(path, title, origin, share_url, share_image, content):
    """Build Schema.org JSON-LD graph without issuing database queries."""
    community_urls = [item["url"] for item in content.get("community", []) if item.get("url")]
    sponsor_data = [
        {"@type": "Organization", "name": s["name"], **({"url": s["url"]} if s.get("url") else {})}
        for s in content.get("sponsors", [])
    ]
    org = {
        "@type": "Organization",
        "@id": f"{origin}/#organization",
        "name": "Vortex Club",
        "url": origin,
        "logo": share_image,
        **({"sameAs": community_urls} if community_urls else {}),
    }
    venue = {
        "@type": "Place",
        "name": "Newton School of Technology, Ajeenkya DY Patil University",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "Pune",
            "addressRegion": "Maharashtra",
            "addressCountry": "IN",
        },
    }

    graph = [org]
    if path == "/":
        graph.extend(
            [
                {
                    "@type": "WebSite",
                    "@id": f"{origin}/#website",
                    "name": SITE_NAME,
                    "alternateName": [
                        "TEKRON Esports",
                        "tekronesports",
                        "TEKRON BGMI",
                        "TEKRON Free Fire",
                        "TEKRON RC",
                        "TEKRON Real Cricket",
                    ],
                    "url": origin,
                    "description": DEFAULT_DESCRIPTION,
                    "inLanguage": "en-IN",
                    "publisher": {"@id": f"{origin}/#organization"},
                },
                {
                    "@type": "Event",
                    "@id": f"{origin}/#event",
                    "name": "TEKRON 3.0 Esports Festival",
                    "alternateName": [
                        "TEKRON Esports",
                        "tekronesports",
                        "TEKRON BGMI",
                        "TEKRON Free Fire",
                        "TEKRON RC",
                        "TEKRON Real Cricket",
                    ],
                    "description": DEFAULT_DESCRIPTION,
                    "startDate": "2027-01-29T00:00:00+05:30",
                    "endDate": "2027-01-31T23:59:59+05:30",
                    "eventAttendanceMode": "https://schema.org/MixedEventAttendanceMode",
                    "eventStatus": "https://schema.org/EventScheduled",
                    "location": venue,
                    "image": [share_image],
                    "organizer": {"@id": f"{origin}/#organization"},
                    **({"sponsor": sponsor_data} if sponsor_data else {}),
                    "offers": {
                        "@type": "Offer",
                        "price": "0",
                        "priceCurrency": "INR",
                        "availability": "https://schema.org/InStock",
                        "url": f"{origin}/tournament",
                    },
                },
                {
                    "@type": "FAQPage",
                    "@id": f"{origin}/#faq",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": question,
                            "acceptedAnswer": {"@type": "Answer", "text": answer},
                        }
                        for question, answer in HOME_FAQS
                    ],
                },
            ]
        )
    else:
        crumbs = [{"@type": "ListItem", "position": 1, "name": "Home", "item": f"{origin}/"}]
        if path.startswith("/tournament/"):
            crumbs.append(
                {
                    "@type": "ListItem",
                    "position": 2,
                    "name": "Tournaments",
                    "item": f"{origin}/tournament",
                }
            )
            crumbs.append(
                {"@type": "ListItem", "position": 3, "name": title or "Event", "item": share_url}
            )
            graph.append(
                {
                    "@type": "SportsEvent",
                    "name": title or "TEKRON 3.0 Tournament",
                    "description": page_description(path, title),
                    "startDate": "2027-01-29T00:00:00+05:30",
                    "endDate": "2027-01-31T23:59:59+05:30",
                    "eventStatus": "https://schema.org/EventScheduled",
                    "location": venue,
                    "image": [share_image],
                    "organizer": {"@id": f"{origin}/#organization"},
                    "url": share_url,
                }
            )
        else:
            crumbs.append(
                {
                    "@type": "ListItem",
                    "position": 2,
                    "name": title or path.strip("/").title(),
                    "item": share_url,
                }
            )
        graph.append({"@type": "BreadcrumbList", "itemListElement": crumbs})

    return _safe_json_ld({"@context": "https://schema.org", "@graph": graph})


@require_GET
@cache_page(3600)
def robots_txt(request):
    origin = _origin(request)
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin",
        "Disallow: /login",
        "Disallow: /logout",
        "Disallow: /register",
        "Disallow: /lookup",
        "Disallow: /availability",
        "Disallow: /health",
        "Disallow: /notices",
        "Disallow: /worker.js",
        "",
        f"Sitemap: {origin}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_GET
@cache_page(3600)
def sitemap_xml(request):
    from .views import festival_events

    origin = _origin(request)
    urls = list(PUBLIC_PATHS) + [f"/tournament/{event.pk}" for event in festival_events()]
    items = []
    for path in urls:
        priority = "1.0" if path == "/" else "0.8" if path.startswith("/tournament") else "0.7"
        changefreq = "daily" if path in {"/", "/matches", "/tournament"} else "weekly"
        loc = escape(origin + path)
        items.append(
            f"  <url><loc>{loc}</loc><changefreq>{changefreq}</changefreq>"
            f"<priority>{priority}</priority></url>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(items)
        + "\n</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


@require_GET
@cache_page(3600)
def llms_txt(request):
    """Concise, factual summary for AI answer engines (AEO)."""
    from .presentation import published_content

    origin = _origin(request)
    content = published_content()
    prize_lines = "\n".join(
        f"- {game}: {amount}" for game, amount in content.get("prize_split", {}).items()
    )
    community_lines = "\n".join(
        f"- {item['name']}: {item['url']}"
        for item in content.get("community", [])
        if item.get("url")
    )
    text = f"""# TEKRON 3.0 · Vortex Club

> Official esports festival site for BGMI, Free Fire and Real Cricket at Newton School of Technology, Ajeenkya DY Patil University, Pune.

## Key Facts
- Event: TEKRON 3.0 Esports Festival
- Also known as: TEKRON Esports, tekronesports, TEKRON BGMI, TEKRON Free Fire, TEKRON RC (Real Cricket)
- Organizer: Vortex Club, Newton School of Technology
- Sponsor: KRAFTON
- Dates: 29–31 January 2027 (IST)
- Venue: Ajeenkya DY Patil University, Pune, Maharashtra, India
- Entry Fee: Free (account-free registration)
- Combined Prize Pool: ₹80,000

## Prize Split
{prize_lines or "- Combined pool: ₹80,000"}

## Formats & Registration
- BGMI: 4-player squad (+1 optional substitute), captain registers all players without accounts.
- Free Fire: 4-player squad (+1 optional substitute), captain registers all players without accounts.
- Real Cricket: Individual entry (1 player, no team required).
- Device Rule: Only mobile phones and tablets are allowed. No emulators or triggers.
- Duplicate Rule: Each player UID can appear once per tournament.

## Key Pages
- Home: {origin}/
- Tournaments & Registration: {origin}/tournament
- Match Centre (Fixtures & Standings): {origin}/matches
- Festival Schedule: {origin}/schedule
- Official Rules: {origin}/rules
- About: {origin}/about
- Contact & Coordinators: {origin}/contact
- Privacy Policy: {origin}/privacy

## Community
{community_lines or "- Official channels listed on the website."}
"""
    return HttpResponse(text, content_type="text/plain; charset=utf-8")

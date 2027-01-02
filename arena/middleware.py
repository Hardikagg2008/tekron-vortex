class SecurityHeadersMiddleware:
    """Attach baseline Content-Security-Policy, Referrer-Policy, and Permissions-Policy headers."""

    CSP = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' https: data:; "
        "media-src 'self' https:; "
        "connect-src 'self'; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import HttpResponse

        if request.method == "POST" and (
            request.path_info.startswith("/register/") or request.path_info == "/lookup"
        ):
            try:
                size = int(request.META.get("CONTENT_LENGTH") or 0)
            except ValueError:
                return HttpResponse(status=400)
            if not 0 <= size <= 65536:
                return HttpResponse("Submission too large.", status=413)
        response = self.get_response(request)
        if response.status_code >= 500:
            from league.monitoring import report_error

            report_error(request, response.status_code)
        policy = self.CSP
        if getattr(request, "turnstile_widget", False):
            origin = "https://challenges.cloudflare.com"
            policy = policy.replace("script-src 'self';", f"script-src 'self' {origin};")
            policy += f"; frame-src {origin}"
        response.setdefault("Content-Security-Policy", policy)
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

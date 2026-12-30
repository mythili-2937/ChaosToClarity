"""Access boundary for the HTTPS deployment."""

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse


class Gateway:
    def __init__(self, app, settings):
        self.app = app
        self.origin = settings.PUBLIC_ORIGIN

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        path = scope["path"]

        async def secure(message):
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out["Cache-Control"] = "private, no-store"
                out["Strict-Transport-Security"] = "max-age=31536000"
                out["X-Content-Type-Options"] = "nosniff"
                out["Referrer-Policy"] = "no-referrer"
                out["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                pdf = out.get("content-type") == "application/pdf"
                out["X-Frame-Options"] = "SAMEORIGIN" if pdf else "DENY"
                out["Content-Security-Policy"] = (
                    "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
                    "img-src 'self' data:; frame-src 'self'; frame-ancestors " +
                    ("'self'" if pdf else "'none'"))
            await send(message)

        async def deny(status, code, extra=None):
            response = JSONResponse({"error": {"code": code, "message": "Access denied.",
                                                "details": None}}, status_code=status, headers=extra)
            await response(scope, receive, secure)

        if path == "/api/v1/health" and scope["method"] == "GET":
            return await self.app(scope, receive, secure)
        if scope["scheme"] != "https" or "https://" + headers.get("host", "").lower() != self.origin:
            print(
                "Gateway validation failed:",
                "scheme=", scope["scheme"],
                "host=", headers.get("host", ""),
                "expected_origin=", self.origin,
                "forwarded_proto=", headers.get("x-forwarded-proto", ""),
                flush=True
            )
            return await deny(403, "HTTPS_OR_HOST")
        if scope["method"] not in ("GET", "HEAD") and headers.get("origin") != self.origin:
            return await deny(403, "ORIGIN")
        await self.app(scope, receive, secure)

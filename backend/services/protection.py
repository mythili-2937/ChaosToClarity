"""Per-process admission control. Counts and timestamps only."""
from collections import deque
from time import monotonic
from fastapi.responses import JSONResponse


class Admission:
    def __init__(self, app, settings):
        self.app = app
        self.settings = settings
        self.window = deque()
        self.active = self.inference = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/") or scope["path"].endswith("/health"):
            return await self.app(scope, receive, send)
        now = monotonic()
        while self.window and now - self.window[0] >= 60:
            self.window.popleft()
        ai = scope["path"].rstrip("/").endswith("/documents/analyze")
        busy = self.active >= self.settings.MAX_CONCURRENT_REQUESTS or (
            ai and self.inference >= self.settings.GEMINI_CONCURRENCY)
        limited = len(self.window) >= self.settings.REQUESTS_PER_MINUTE
        if busy or limited:
            delay = max(1, int(61 - (now - self.window[0]))) if limited else 2
            response = JSONResponse({"error": {"code": "RATE_LIMIT" if limited else "BUSY",
                "message": f"Server busy. Retry in {delay} seconds.", "details": None}},
                status_code=429, headers={"Retry-After": str(delay)})
            return await response(scope, receive, send)
        self.window.append(now)
        self.active += 1
        self.inference += int(ai)
        try:
            await self.app(scope, receive, send)
        finally:
            self.active -= 1
            self.inference -= int(ai)


class ProviderFailure(Exception):
    messages = {
        "AI_CONFIG": "Set GEMINI_API_KEY and GEMINI_MODEL on the server and restart.",
        "AI_KEY": "Gemini rejected the API key or access. Check the server credentials.",
        "AI_MODEL": "The configured Gemini model is unavailable. Check model access and structured output support.",
        "AI_QUOTA": "Gemini quota is exhausted. Check usage or retry after the quota resets.",
        "AI_TIMEOUT": "Gemini timed out. Retry later or use a shorter document.",
        "AI_TEMPORARY": "Gemini is temporarily unavailable. Retry later.",
        "AI_RESPONSE": "Gemini returned an incomplete or invalid analysis. Review the file and retry.",
        "AI_SCHEMA": "Gemini rejected the response schema. Check the server integration.",
        "AI_SIZE": "Gemini rejected the input size. Try a shorter document.",
        "AI_VALIDATION": "Gemini replied, but its output failed local format validation. Retry analysis.",
        "AI_BUILD": "Local processing of the extracted rules failed. Review the source and retry.",
        "AI_REQUEST": "Gemini rejected the request. Check the server diagnostic code.",
    }

    def __init__(self, code):
        self.code = code
        super().__init__(code)


async def provider_error(request, exc):
    return JSONResponse({"error": {"code": exc.code, "message": exc.messages[exc.code], "details": None}},
                        status_code=503, headers={"Cache-Control": "no-store"})

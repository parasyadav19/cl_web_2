import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from main import app

@app.middleware("http")
async def strip_prefix(request, call_next):
    # Vercel /api/index/docs bhejta hai, FastAPI ko /docs chahiye
    if request.url.path.startswith("/api/index"):
        new_path = request.url.path[len("/api/index"):] or "/"
        request.scope["path"] = new_path
        request.scope["raw_path"] = new_path.encode()
    return await call_next(request)


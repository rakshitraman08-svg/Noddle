import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.database import Base, engine
from app.seed import seed
from app.routers import auth as auth_router
from app.routers import stocks as stocks_router
from app.routers import fno as fno_router
from app.routers import portfolio as portfolio_router
from app.routers import account as account_router

Base.metadata.create_all(bind=engine)
seed()

app = FastAPI(title="Noddle", description="Swipe-to-trade broker demo", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(stocks_router.router)
app.include_router(fno_router.router)
app.include_router(portfolio_router.router)
app.include_router(portfolio_router.orders_router)
app.include_router(account_router.router)

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Noddle"}


# IMPORTANT: this catch-all must be registered LAST. Starlette matches
# routes in the order they were added, and a "/{path:path}" route would
# otherwise swallow every /api/* request registered after it.
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/")
    def serve_index():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

    @app.get("/{path:path}")
    def serve_frontend_files(path: str):
        full_path = os.path.join(FRONTEND_DIR, path)
        if os.path.isfile(full_path):
            return FileResponse(full_path)
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.database import Base, engine
from app.routes import chatbot, invoices, templates

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-Powered Invoice Generator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.UPLOAD_DIR.parent.exists():
    app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR.parent)), name="uploads")

API_PREFIX = "/api/v1"
app.include_router(templates.router, prefix=API_PREFIX)
app.include_router(chatbot.router, prefix=API_PREFIX)
app.include_router(invoices.router, prefix=API_PREFIX)

if settings.FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=str(settings.FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(settings.FRONTEND_DIR / "js")), name="js")
    app.mount("/static", StaticFiles(directory=str(settings.FRONTEND_DIR)), name="frontend")

    @app.get("/")
    def serve_index():
        return FileResponse(settings.FRONTEND_DIR / "index.html")
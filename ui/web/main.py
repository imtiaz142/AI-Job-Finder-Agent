"""FastAPI web application for AI Job Finder Agent."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pathlib import Path

from utils.logger import get_logger
from utils.config import get_settings
from ui.web.routes import jobs, cover_letters, export

logger = get_logger(__name__)
settings = get_settings()

# Create FastAPI app
app = FastAPI(
    title="AI Job Finder Agent",
    description="Automate your job search and cover letter generation",
    version="1.0.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Include routers
app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
app.include_router(cover_letters.router, prefix="/api/cover-letters", tags=["cover-letters"])
app.include_router(export.router, prefix="/api/export", tags=["export"])


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main dashboard page."""
    static_dir = Path(__file__).parent / "static"
    index_file = static_dir / "index.html"
    
    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            return f.read()
    else:
        return """
        <html>
            <head><title>AI Job Finder Agent</title></head>
            <body>
                <h1>AI Job Finder Agent</h1>
                <p>API is running. Frontend files not found.</p>
                <p>API documentation: <a href="/docs">/docs</a></p>
            </body>
        </html>
        """


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "ui.web.main:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=settings.web_reload,
    )


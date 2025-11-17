"""
Breaking News Detection System - Main API
FastAPI-based REST API for real-time breaking news detection
"""

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import uvicorn
from typing import List, Dict
import logging
import os

from news_processor import NewsProcessor
from models import NewsArticle, BreakingNewsResponse, SystemStats

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global news processor instance
news_processor = NewsProcessor()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup: Initialize processor
    logger.info("Starting Breaking News Detection System...")
    await news_processor.initialize()
    
    yield
    
    # Shutdown: Cleanup
    logger.info("Shutting down Breaking News Detection System...")
    await news_processor.cleanup()


# Initialize FastAPI app
app = FastAPI(
    title="Breaking News Detection API",
    description="Real-time news stream processing with intelligent breaking news classification",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files if directory exists
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/health")
async def health_check():
    """API health check"""
    return {
        "status": "online",
        "service": "Breaking News Detection System",
        "version": "1.0.0"
    }


@app.get("/")
async def serve_frontend():
    """Serve the web interface"""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    index_path = os.path.join(static_dir, "index.html")
    
    if os.path.exists(index_path):
        return FileResponse(index_path)
    else:
        # If static files don't exist, return API info
        return {
            "status": "online",
            "service": "Breaking News Detection System",
            "version": "1.0.0",
            "message": "Web interface not found. Please create static/index.html or visit /docs for API documentation"
        }


@app.get("/api/breaking-news", response_model=List[BreakingNewsResponse])
async def get_breaking_news(
    min_score: float = 30.0,
    max_age_hours: int = 168  # Changed from 24 to 168 (7 days) for historical data
):
    """
    Get currently active breaking news
    
    Args:
        min_score: Minimum breaking score threshold (0-100)
        max_age_hours: Maximum age in hours for breaking news (default: 168 = 7 days)
    
    Returns:
        List of breaking news articles
    """
    try:
        breaking_news = news_processor.get_breaking_news(
            min_score=min_score,
            max_age_hours=max_age_hours
        )
        logger.info(f"Returning {len(breaking_news)} breaking news articles")
        return breaking_news
    except Exception as e:
        logger.error(f"Error fetching breaking news: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stats", response_model=SystemStats)
async def get_system_stats():
    """Get system processing statistics"""
    try:
        return news_processor.get_stats()
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/debug")
async def debug_info():
    """Debug endpoint to see internal state"""
    try:
        return {
            "total_articles": len(news_processor.articles),
            "breaking_news_stored": len(news_processor.breaking_news),
            "breaking_news_titles": [
                {
                    "title": news.title,
                    "score": news.breaking_score,
                    "pubDate": news.pubDate
                }
                for news in news_processor.breaking_news.values()
            ],
            "has_reference_time": hasattr(news_processor, '_reference_time'),
            "reference_time": str(news_processor._reference_time) if hasattr(news_processor, '_reference_time') else None
        }
    except Exception as e:
        logger.error(f"Error in debug endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ingest")
async def ingest_news(article: NewsArticle, background_tasks: BackgroundTasks):
    """
    Ingest a new news article for processing
    
    Args:
        article: News article to process
    """
    try:
        # Process article in background to avoid blocking
        background_tasks.add_task(news_processor.process_article, article)
        return {"status": "accepted", "article_id": article.guid}
    except Exception as e:
        logger.error(f"Error ingesting article: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ingest-batch")
async def ingest_batch(articles: List[NewsArticle], background_tasks: BackgroundTasks):
    """
    Ingest multiple news articles for processing
    
    Args:
        articles: List of news articles to process
    """
    try:
        background_tasks.add_task(news_processor.process_batch, articles)
        return {
            "status": "accepted",
            "count": len(articles)
        }
    except Exception as e:
        logger.error(f"Error ingesting batch: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/load-csv")
async def load_csv(
    file_path: str = "bbc_news.csv",
    simulate_realtime: bool = True,
    background_tasks: BackgroundTasks = None
):
    """
    Load news from CSV file and simulate real-time stream
    
    Args:
        file_path: Path to CSV file
        simulate_realtime: Whether to simulate real-time processing
    """
    try:
        if simulate_realtime and background_tasks:
            background_tasks.add_task(
                news_processor.load_and_process_csv,
                file_path,
                simulate_realtime
            )
            return {"status": "processing", "file": file_path}
        else:
            count = await news_processor.load_and_process_csv(file_path, False)
            return {"status": "completed", "articles_processed": count}
    except Exception as e:
        logger.error(f"Error loading CSV: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/clear")
async def clear_data():
    """Clear all stored news data"""
    try:
        news_processor.clear_all()
        return {"status": "cleared"}
    except Exception as e:
        logger.error(f"Error clearing data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
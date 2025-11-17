"""
Data models for the Breaking News Detection System
"""

from pydantic import BaseModel, Field
from typing import Optional


class NewsArticle(BaseModel):
    """Incoming news article model"""
    title: str = Field(..., description="Article title")
    pubDate: str = Field(..., description="Publication date (RFC 2822 format)")
    guid: str = Field(..., description="Unique article identifier")
    link: str = Field(..., description="Article URL")
    description: str = Field(..., description="Article description/summary")
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Breaking: Major event unfolds",
                "pubDate": "Mon, 07 Mar 2022 08:01:56 GMT",
                "guid": "https://example.com/news/12345",
                "link": "https://example.com/news/12345",
                "description": "Details about the major event..."
            }
        }


class BreakingNewsResponse(NewsArticle):
    """Breaking news article with additional metadata"""
    breaking_score: float = Field(..., description="Breaking news score (0-100)")
    detected_at: str = Field(..., description="When the article was detected as breaking")
    related_count: int = Field(default=0, description="Number of related articles in cluster")
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Breaking: Major event unfolds",
                "pubDate": "Mon, 07 Mar 2022 08:01:56 GMT",
                "guid": "https://example.com/news/12345",
                "link": "https://example.com/news/12345",
                "description": "Details about the major event...",
                "breaking_score": 85.5,
                "detected_at": "2022-03-07T08:15:30",
                "related_count": 3
            }
        }


class SystemStats(BaseModel):
    """System statistics model"""
    total_processed: int = Field(default=0, description="Total articles processed")
    breaking_detected: int = Field(default=0, description="Total breaking news detected")
    avg_score: float = Field(default=0.0, description="Average breaking score")
    last_processed: Optional[str] = Field(default=None, description="Last processing timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "total_processed": 150,
                "breaking_detected": 12,
                "avg_score": 67.3,
                "last_processed": "2022-03-07T08:15:30"
            }
        }
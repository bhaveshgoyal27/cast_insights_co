"""
News Processor - Core breaking news detection logic
Handles article processing, scoring, and classification
"""

import asyncio
import csv
from datetime import datetime, timedelta
from typing import List, Dict, Set
import logging
from collections import defaultdict
import re

from models import NewsArticle, BreakingNewsResponse, SystemStats

logger = logging.getLogger(__name__)


class NewsProcessor:
    """Processes news articles and detects breaking news in real-time"""
    
    def __init__(self):
        # In-memory storage (In production, use Redis/PostgreSQL)
        self.articles: Dict[str, NewsArticle] = {}
        self.breaking_news: Dict[str, BreakingNewsResponse] = {}
        self.stats = {
            "total_processed": 0,
            "breaking_detected": 0,
            "avg_score": 0.0,
            "last_processed": None
        }
        
        # Breaking news keywords (weighted)
        self.urgent_keywords = {
            "breaking": 10,
            "urgent": 10,
            "emergency": 9,
            "crisis": 8,
            "war": 7,
            "attack": 7,
            "disaster": 8,
            "explosion": 7,
            "fire": 6,
            "crash": 6,
            "shooting": 8,
            "bombing": 9,
            "conflict": 6,
            "catastrophic": 8,
            "devastating": 7,
            "killed": 7,
            "death": 6,
            "injured": 6,
            "evacuate": 7,
            "alert": 6,
            "soars": 5,
            "plunges": 5,
            "unprecedented": 6
        }
        
        # Topic clusters for detecting related stories
        self.topic_clusters: Dict[str, List[str]] = defaultdict(list)
        
    async def initialize(self):
        """Initialize the processor"""
        logger.info("NewsProcessor initialized")
        
    async def cleanup(self):
        """Cleanup resources"""
        logger.info("NewsProcessor cleanup completed")
        
    def calculate_breaking_score(self, article: NewsArticle) -> float:
        """
        Calculate breaking news score (0-100)
        
        Scoring factors:
        1. Keyword urgency (0-30 points)
        2. Topic clustering (0-40 points)
        3. Recency (0-30 points)
        """
        score = 0.0
        
        # 1. Keyword urgency analysis (0-30 points)
        keyword_score = self._calculate_keyword_score(article)
        score += min(keyword_score, 30)
        
        # 2. Topic clustering - multiple related articles (0-40 points)
        cluster_score = self._calculate_cluster_score(article)
        score += min(cluster_score, 40)
        
        # 3. Recency bonus (0-30 points)
        recency_score = self._calculate_recency_score(article)
        score += min(recency_score, 30)
        
        # Debug logging
        logger.debug(f"Score breakdown for '{article.title[:40]}...': "
                    f"Keywords={keyword_score:.1f}, Cluster={cluster_score:.1f}, "
                    f"Recency={recency_score:.1f}, Total={score:.1f}")
        
        return min(score, 100.0)
    
    def _calculate_keyword_score(self, article: NewsArticle) -> float:
        """Calculate score based on urgent keywords"""
        score = 0.0
        text = f"{article.title} {article.description}".lower()
        
        for keyword, weight in self.urgent_keywords.items():
            # Count occurrences of each keyword
            count = text.count(keyword)
            if count > 0:
                # Title matches get full weight, description gets 60%
                if keyword in article.title.lower():
                    score += weight * count
                else:
                    score += weight * 0.6 * count
        
        return score
    
    def _calculate_cluster_score(self, article: NewsArticle) -> float:
        """
        Calculate score based on topic clustering
        More related articles = higher breaking news probability
        """
        score = 0.0
        time_window = timedelta(hours=6)
        article_time = self._parse_date(article.pubDate)
        
        # Find related articles within time window
        related_count = 0
        for other_guid, other_article in self.articles.items():
            if other_guid == article.guid:
                continue
                
            other_time = self._parse_date(other_article.pubDate)
            if abs((article_time - other_time).total_seconds()) < time_window.total_seconds():
                similarity = self._calculate_similarity(
                    article.title,
                    other_article.title
                )
                if similarity > 0.25:  # 25% similarity threshold
                    related_count += 1
        
        # More related articles = higher score
        score = related_count * 15
        
        # Update topic clusters
        topic_key = self._extract_topic_key(article)
        self.topic_clusters[topic_key].append(article.guid)
        
        return score
    
    def _calculate_recency_score(self, article: NewsArticle) -> float:
        """Calculate score based on how recent the article is"""
        article_time = self._parse_date(article.pubDate)
        
        # For historical data processing, use the latest article date as "now"
        # In production, you'd use datetime.utcnow()
        if not hasattr(self, '_reference_time'):
            # Find the most recent article date to use as reference
            if self.articles:
                latest_time = max(self._parse_date(a.pubDate) for a in self.articles.values())
                self._reference_time = latest_time
            else:
                self._reference_time = article_time
        
        now = self._reference_time
        age = now - article_time
        
        age_hours = age.total_seconds() / 3600
        
        if age_hours < 2:
            return 30  # Very recent
        elif age_hours < 6:
            return 20  # Recent
        elif age_hours < 12:
            return 10  # Somewhat recent
        else:
            return 0
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate Jaccard similarity between two texts"""
        # Simple word-based similarity
        words1 = set(self._tokenize(text1.lower()))
        words2 = set(self._tokenize(text2.lower()))
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization"""
        # Remove punctuation and split
        words = re.findall(r'\b\w+\b', text)
        # Filter out common stop words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        return [w for w in words if w not in stop_words and len(w) > 2]
    
    def _extract_topic_key(self, article: NewsArticle) -> str:
        """Extract a simple topic key from article"""
        words = self._tokenize(article.title.lower())
        # Take top 3 significant words
        return "_".join(sorted(words[:3]))
    
    def _parse_date(self, date_str: str) -> datetime:
        """Parse RFC 2822 date format"""
        try:
            # Handle RFC 2822 format: "Mon, 07 Mar 2022 08:01:56 GMT"
            return datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %Z")
        except Exception as e:
            logger.warning(f"Error parsing date {date_str}: {e}")
            return datetime.utcnow()
    
    async def process_article(self, article: NewsArticle):
        """Process a single article and detect if it's breaking news"""
        # Store article
        self.articles[article.guid] = article
        
        # Calculate breaking score
        score = self.calculate_breaking_score(article)
        
        # Update stats
        self.stats["total_processed"] += 1
        self.stats["last_processed"] = datetime.utcnow().isoformat()
        
        # Debug logging
        logger.info(f"Processed: {article.title[:60]}... | Score: {score:.1f}")
        
        # If score is above threshold, mark as breaking
        if score >= 30.0:
            breaking = BreakingNewsResponse(
                **article.dict(),
                breaking_score=score,
                detected_at=datetime.utcnow().isoformat(),
                related_count=len(self.topic_clusters.get(self._extract_topic_key(article), [])) - 1
            )
            self.breaking_news[article.guid] = breaking
            self.stats["breaking_detected"] += 1
            
            logger.info(f"🔴 BREAKING NEWS DETECTED: {article.title[:30]}... (Score: {score:.1f})")
        else:
            logger.info(f"   Not breaking (score {score:.1f} < 30.0)")
        
        # Update average score
        if self.stats["breaking_detected"] > 0:
            total_score = sum(b.breaking_score for b in self.breaking_news.values())
            self.stats["avg_score"] = total_score / self.stats["breaking_detected"]
    
    async def process_batch(self, articles: List[NewsArticle]):
        """Process multiple articles"""
        for article in articles:
            await self.process_article(article)
    
    def get_breaking_news(
        self,
        min_score: float = 30.0,
        max_age_hours: int = 24
    ) -> List[BreakingNewsResponse]:
        """Get currently active breaking news"""
        
        # For historical data, calculate age from the reference time, not current time
        if hasattr(self, '_reference_time'):
            cutoff_time = self._reference_time - timedelta(hours=max_age_hours)
        else:
            cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
        
        filtered = [
            news for news in self.breaking_news.values()
            if news.breaking_score >= min_score
            and self._parse_date(news.pubDate) >= cutoff_time
        ]
        
        # Sort by score descending
        return sorted(filtered, key=lambda x: x.breaking_score, reverse=True)
    
    def get_stats(self) -> SystemStats:
        """Get system statistics"""
        return SystemStats(**self.stats)
    
    async def load_and_process_csv(
        self,
        file_path: str,
        simulate_realtime: bool = True
    ) -> int:
        """Load articles from CSV and process them"""
        articles = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    article = NewsArticle(
                        title=row['title'],
                        pubDate=row['pubDate'],
                        guid=row['guid'],
                        link=row['link'],
                        description=row['description']
                    )
                    articles.append(article)
        except Exception as e:
            logger.error(f"Error reading CSV: {e}")
            raise
        
        logger.info(f"Loaded {len(articles)} articles from {file_path}")
        
        # Sort by date to simulate chronological stream
        articles.sort(key=lambda x: self._parse_date(x.pubDate))
        
        if simulate_realtime:
            # Simulate real-time processing with delays
            for i, article in enumerate(articles, 1):
                logger.info(f"Processing article {i}/{len(articles)}: {article.title[:50]}...")
                await self.process_article(article)
                await asyncio.sleep(0.5)  # Simulate processing delay
        else:
            # Process all at once
            for i, article in enumerate(articles, 1):
                logger.info(f"Processing article {i}/{len(articles)}: {article.title[:50]}...")
                await self.process_article(article)
        
        logger.info(f"Completed processing. Breaking news detected: {self.stats['breaking_detected']}")
        return len(articles)
    
    def clear_all(self):
        """Clear all stored data"""
        self.articles.clear()
        self.breaking_news.clear()
        self.topic_clusters.clear()
        self.stats = {
            "total_processed": 0,
            "breaking_detected": 0,
            "avg_score": 0.0,
            "last_processed": None
        }
        # Reset reference time for recency calculations
        if hasattr(self, '_reference_time'):
            delattr(self, '_reference_time')
        logger.info("All data cleared")
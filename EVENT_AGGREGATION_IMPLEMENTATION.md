# Event Aggregation Layer Implementation Plan

## Overview

This document outlines the implementation of a smart event aggregation system that fetches events from external APIs (Eventbrite, Luma, Meetup) via background jobs and stores them in our database for fast, reliable user queries.

## Architecture

```
┌─────────────────────────────────────────────────┐
│          User Query (Chat Interface)            │
└─────────────────────┬───────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────┐
│     Your Internal Event Search (Supabase)       │
│  - Single unified schema                        │
│  - Fast queries (indexed)                       │
│  - No API rate limits                           │
└─────────────────────┬───────────────────────────┘
                      ▲
                      │
            ┌─────────┴─────────┐
            │  Ingestion Layer  │ (Background job - runs daily)
            └─────────┬─────────┘
                      │
        ┌─────────────┼─────────────┐
        ▼             ▼             ▼
    Eventbrite    Luma/Lu.ma    [Future APIs]
```

## Benefits

✅ **No Real-Time API Dependency**: User search is instant, no waiting for external APIs
✅ **No Rate Limits**: Your DB, your rules
✅ **Easy to Expand**: Add new sources without changing search logic
✅ **Enrichment Possible**: Add your own data (company matching, relevance scores)
✅ **Caching Built-in**: Events are pre-fetched and stored
✅ **Quality Control**: Filter spam/irrelevant events during ingestion

## Implementation Timeline

**Total Effort:** 4-5 hours

| Phase | Time | Description |
|-------|------|-------------|
| Database Schema | 30 min | Create events table with indexes |
| Ingestion Service | 2 hours | Build event fetching and normalization |
| Search Service | 30 min | Query internal database |
| Cron Job | 15 min | Schedule daily sync |
| Workflow Integration | 30 min | Add search_events node |
| Testing | 1 hour | Verify ingestion and search |

---

## Phase 1: Database Schema

**File:** `backend/migrations/add_events_table.sql`

```sql
-- Create events table
CREATE TABLE events (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Core fields (normalized from all sources)
  title VARCHAR(500) NOT NULL,
  description TEXT,
  start_date TIMESTAMPTZ NOT NULL,
  end_date TIMESTAMPTZ,

  -- Location (normalized)
  location_name VARCHAR(200),
  location_city VARCHAR(100),
  location_country VARCHAR(100),
  is_virtual BOOLEAN DEFAULT false,

  -- Categorization
  category VARCHAR(100), -- "tech", "startup", "career", "networking"
  tags TEXT[], -- ["fintech", "AI", "web3"]
  industry VARCHAR(200), -- Maps to your industry ontology

  -- Metadata
  organizer VARCHAR(200),
  attendee_count INTEGER,
  max_capacity INTEGER,
  registration_url TEXT,
  image_url TEXT,

  -- Source tracking
  source VARCHAR(50) NOT NULL, -- "eventbrite", "luma", "manual"
  external_id VARCHAR(200), -- Original event ID from source
  source_url TEXT,

  -- Enrichment (added by your system)
  relevance_score FLOAT, -- Career relevance: 0.0-1.0
  matched_companies TEXT[], -- Companies mentioned/attending

  -- Housekeeping
  is_active BOOLEAN DEFAULT true,
  last_synced_at TIMESTAMPTZ DEFAULT NOW(),
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for fast queries
CREATE INDEX idx_events_start_date ON events(start_date);
CREATE INDEX idx_events_location_city ON events(location_city);
CREATE INDEX idx_events_category ON events(category);
CREATE INDEX idx_events_industry ON events(industry);
CREATE INDEX idx_events_tags ON events USING GIN(tags);
CREATE INDEX idx_events_source_external_id ON events(source, external_id);

-- Full-text search on title + description
CREATE INDEX idx_events_search ON events USING GIN(
  to_tsvector('english', COALESCE(title, '') || ' ' || COALESCE(description, ''))
);

-- Unique constraint: prevent duplicate events from same source
CREATE UNIQUE INDEX idx_events_unique_source ON events(source, external_id);
```

---

## Phase 2: Ingestion Service

**File:** `backend/services/event_ingestion_service.py`

```python
"""
Event Ingestion Service
Fetches events from external sources and normalizes into internal schema
Runs as background job (cron: daily)
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import asyncio
import logging
from backend.services.eventbrite_client import EventbriteClient
from backend.services.luma_client import LumaClient
from backend.utils.db_auth import db

logger = logging.getLogger(__name__)


class EventIngestionService:
    """
    Main ingestion service that coordinates fetching from all sources
    """

    def __init__(self):
        self.eventbrite_client = EventbriteClient()
        self.luma_client = LumaClient()
        # Add more sources here as needed

    async def ingest_all_sources(self) -> int:
        """
        Main ingestion entry point - runs all source ingestions in parallel
        Returns total number of events ingested
        """
        logger.info("Starting event ingestion from all sources...")

        results = await asyncio.gather(
            self.ingest_eventbrite(),
            self.ingest_luma(),
            # Add more sources here
            return_exceptions=True
        )

        # Count successful ingestions
        total_ingested = 0
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Source {i} failed: {result}")
            elif isinstance(result, int):
                total_ingested += result

        logger.info(f"Ingestion complete: {total_ingested} events processed")
        return total_ingested

    async def ingest_eventbrite(self) -> int:
        """
        Fetch events from Eventbrite API
        Returns number of events ingested
        """
        logger.info("Fetching events from Eventbrite...")

        # Target locations (start narrow, expand later)
        locations = ["Amsterdam", "Berlin", "London"]
        categories = ["tech", "startup", "career", "business", "networking"]

        events_added = 0

        for location in locations:
            for category in categories:
                try:
                    # Fetch from Eventbrite API
                    raw_events = await self.eventbrite_client.search_events(
                        location=location,
                        category=category,
                        start_date=datetime.now(),
                        end_date=datetime.now() + timedelta(days=90)
                    )

                    # Normalize and store
                    for raw_event in raw_events:
                        normalized = self._normalize_eventbrite(raw_event)

                        # Quality filter (career-relevant only)
                        if self._is_career_relevant(normalized):
                            await self._upsert_event(normalized)
                            events_added += 1

                except Exception as e:
                    logger.error(f"Failed to fetch Eventbrite events for {location}/{category}: {e}")

        logger.info(f"Eventbrite ingestion complete: {events_added} events")
        return events_added

    async def ingest_luma(self) -> int:
        """
        Fetch events from Luma/Lu.ma API
        Returns number of events ingested
        """
        logger.info("Fetching events from Luma...")

        # Luma is great for tech/startup events
        locations = ["Amsterdam", "Berlin", "London"]
        events_added = 0

        for location in locations:
            try:
                raw_events = await self.luma_client.search_events(
                    location=location,
                    start_date=datetime.now(),
                    end_date=datetime.now() + timedelta(days=90)
                )

                for raw_event in raw_events:
                    normalized = self._normalize_luma(raw_event)

                    if self._is_career_relevant(normalized):
                        await self._upsert_event(normalized)
                        events_added += 1

            except Exception as e:
                logger.error(f"Failed to fetch Luma events for {location}: {e}")

        logger.info(f"Luma ingestion complete: {events_added} events")
        return events_added

    def _normalize_eventbrite(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert Eventbrite format to internal schema

        Eventbrite API response structure:
        {
          "id": "123456",
          "name": {"text": "Tech Meetup Amsterdam"},
          "description": {"text": "Join us for..."},
          "start": {"utc": "2025-01-15T18:00:00Z"},
          "end": {"utc": "2025-01-15T21:00:00Z"},
          "venue": {
            "name": "TechHub",
            "address": {"city": "Amsterdam", "country": "NL"}
          },
          "online_event": false,
          "url": "https://eventbrite.com/e/123456",
          "logo": {"url": "https://..."}
        }
        """
        return {
            "title": raw.get("name", {}).get("text", ""),
            "description": raw.get("description", {}).get("text", ""),
            "start_date": raw.get("start", {}).get("utc"),
            "end_date": raw.get("end", {}).get("utc"),
            "location_name": raw.get("venue", {}).get("name"),
            "location_city": raw.get("venue", {}).get("address", {}).get("city"),
            "location_country": raw.get("venue", {}).get("address", {}).get("country"),
            "is_virtual": raw.get("online_event", False),
            "organizer": raw.get("organizer", {}).get("name"),
            "registration_url": raw.get("url"),
            "image_url": raw.get("logo", {}).get("url"),
            "source": "eventbrite",
            "external_id": str(raw.get("id")),
            "source_url": raw.get("url"),
            "category": self._categorize(raw),
            "tags": self._extract_tags(raw),
            "industry": self._map_to_industry(raw),
            "attendee_count": raw.get("capacity", 0),
        }

    def _normalize_luma(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert Luma format to internal schema

        Luma API response structure (example):
        {
          "api_id": "evt-abc123",
          "name": "Startup Founders Dinner",
          "description": "...",
          "start_at": "2025-01-20T19:00:00Z",
          "end_at": "2025-01-20T22:00:00Z",
          "location": "Amsterdam, Netherlands",
          "url": "https://lu.ma/abc123",
          "cover_url": "https://..."
        }
        """
        return {
            "title": raw.get("name", ""),
            "description": raw.get("description", ""),
            "start_date": raw.get("start_at"),
            "end_date": raw.get("end_at"),
            "location_name": raw.get("location"),
            "location_city": self._extract_city_from_location(raw.get("location")),
            "location_country": self._extract_country_from_location(raw.get("location")),
            "is_virtual": "virtual" in (raw.get("location") or "").lower(),
            "registration_url": raw.get("url"),
            "image_url": raw.get("cover_url"),
            "source": "luma",
            "external_id": raw.get("api_id"),
            "source_url": raw.get("url"),
            "category": "startup",  # Luma is mostly startup/tech
            "tags": ["startup", "tech"],
            "industry": "Technology",
        }

    def _is_career_relevant(self, event: Dict[str, Any]) -> bool:
        """
        Filter out non-career events (parties, concerts, fitness, etc.)

        Returns True if event is career-relevant (networking, conferences, workshops)
        """
        title_lower = (event.get("title") or "").lower()
        desc_lower = (event.get("description") or "").lower()

        # Positive signals - career-related keywords
        career_keywords = [
            "networking", "meetup", "conference", "workshop", "career",
            "hiring", "jobs", "tech", "startup", "founder", "developer",
            "engineer", "design", "product", "marketing", "sales",
            "business", "entrepreneur", "pitch", "demo day", "hackathon",
            "summit", "forum", "seminar", "webinar", "training"
        ]

        # Negative signals - filter these out
        spam_keywords = [
            "concert", "party", "festival", "club", "dj", "dance",
            "yoga", "fitness", "dating", "singles", "speed dating",
            "nightclub", "karaoke", "trivia", "comedy show"
        ]

        has_positive = any(kw in title_lower or kw in desc_lower for kw in career_keywords)
        has_negative = any(kw in title_lower or kw in desc_lower for kw in spam_keywords)

        return has_positive and not has_negative

    def _categorize(self, raw_event: Dict[str, Any]) -> str:
        """
        Categorize event based on title/description
        Returns: "tech", "startup", "career", "networking", "conference"
        """
        text = f"{raw_event.get('name', {}).get('text', '')} {raw_event.get('description', {}).get('text', '')}".lower()

        if any(kw in text for kw in ["conference", "summit", "forum"]):
            return "conference"
        elif any(kw in text for kw in ["startup", "founder", "pitch", "demo"]):
            return "startup"
        elif any(kw in text for kw in ["networking", "meetup", "drinks"]):
            return "networking"
        elif any(kw in text for kw in ["career", "job", "hiring", "recruitment"]):
            return "career"
        elif any(kw in text for kw in ["tech", "developer", "engineer", "code"]):
            return "tech"
        else:
            return "business"

    def _extract_tags(self, raw_event: Dict[str, Any]) -> List[str]:
        """
        Extract relevant tags from event title/description
        """
        text = f"{raw_event.get('name', {}).get('text', '')} {raw_event.get('description', {}).get('text', '')}".lower()

        tag_keywords = {
            "ai", "machine learning", "ml", "artificial intelligence",
            "blockchain", "web3", "crypto", "fintech", "healthtech",
            "saas", "cloud", "devops", "frontend", "backend",
            "design", "ux", "ui", "product management", "sales"
        }

        found_tags = []
        for tag in tag_keywords:
            if tag in text:
                found_tags.append(tag)

        return list(set(found_tags))[:5]  # Max 5 tags

    def _map_to_industry(self, raw_event: Dict[str, Any]) -> Optional[str]:
        """
        Map event to your existing industry ontology
        Returns industry name that matches your companies table
        """
        text = f"{raw_event.get('name', {}).get('text', '')} {raw_event.get('description', {}).get('text', '')}".lower()

        # Map to your existing industries
        industry_mapping = {
            "fintech": "Financial Technology",
            "healthtech": "Healthcare Technology",
            "saas": "Software as a Service",
            "ai": "Artificial Intelligence",
            "blockchain": "Blockchain & Web3",
            "ecommerce": "E-commerce",
        }

        for keyword, industry in industry_mapping.items():
            if keyword in text:
                return industry

        return "Technology"  # Default

    def _extract_city_from_location(self, location: Optional[str]) -> Optional[str]:
        """Extract city from location string like 'Amsterdam, Netherlands'"""
        if not location:
            return None
        return location.split(",")[0].strip()

    def _extract_country_from_location(self, location: Optional[str]) -> Optional[str]:
        """Extract country from location string like 'Amsterdam, Netherlands'"""
        if not location or "," not in location:
            return None
        return location.split(",")[1].strip()

    async def _upsert_event(self, event: Dict[str, Any]):
        """
        Insert or update event in database
        Uses (source, external_id) as unique key
        """
        try:
            # Check if exists by (source, external_id)
            existing = await db.query(
                "SELECT id FROM events WHERE source = %s AND external_id = %s",
                event["source"], event["external_id"]
            )

            if existing:
                # Update existing event
                await db.execute("""
                    UPDATE events SET
                        title = %s,
                        description = %s,
                        start_date = %s,
                        end_date = %s,
                        location_city = %s,
                        registration_url = %s,
                        last_synced_at = NOW(),
                        updated_at = NOW()
                    WHERE source = %s AND external_id = %s
                """,
                    event["title"], event["description"], event["start_date"],
                    event["end_date"], event["location_city"], event["registration_url"],
                    event["source"], event["external_id"]
                )
            else:
                # Insert new event
                await db.execute("""
                    INSERT INTO events
                    (title, description, start_date, end_date, location_name,
                     location_city, location_country, is_virtual, category,
                     tags, industry, organizer, registration_url, image_url,
                     source, external_id, source_url)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                    event["title"], event["description"], event["start_date"],
                    event.get("end_date"), event.get("location_name"),
                    event.get("location_city"), event.get("location_country"),
                    event.get("is_virtual", False), event.get("category"),
                    event.get("tags", []), event.get("industry"),
                    event.get("organizer"), event["registration_url"],
                    event.get("image_url"), event["source"],
                    event["external_id"], event.get("source_url")
                )

        except Exception as e:
            logger.error(f"Failed to upsert event {event.get('title')}: {e}")
            raise
```

---

## Phase 3: External API Clients

### Eventbrite Client

**File:** `backend/services/eventbrite_client.py`

```python
"""
Eventbrite API Client
https://www.eventbrite.com/platform/api
"""

import aiohttp
from typing import List, Dict, Any
from datetime import datetime
import os

class EventbriteClient:
    BASE_URL = "https://www.eventbriteapi.com/v3"

    def __init__(self):
        self.api_key = os.getenv("EVENTBRITE_API_KEY")
        if not self.api_key:
            raise ValueError("EVENTBRITE_API_KEY not set in environment")

    async def search_events(
        self,
        location: str,
        category: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Search for events by location and category

        Args:
            location: City name (e.g., "Amsterdam")
            category: Event category (e.g., "tech", "business")
            start_date: Start date for search range
            end_date: End date for search range

        Returns:
            List of event dictionaries
        """
        params = {
            "location.address": location,
            "categories": self._map_category(category),
            "start_date.range_start": start_date.isoformat(),
            "start_date.range_end": end_date.isoformat(),
            "expand": "venue,organizer",
        }

        async with aiohttp.ClientSession() as session:
            headers = {"Authorization": f"Bearer {self.api_key}"}

            async with session.get(
                f"{self.BASE_URL}/events/search/",
                params=params,
                headers=headers
            ) as response:
                response.raise_for_status()
                data = await response.json()
                return data.get("events", [])

    def _map_category(self, category: str) -> str:
        """
        Map our category to Eventbrite category ID
        Eventbrite category IDs: https://www.eventbrite.com/platform/api#/reference/category/list
        """
        category_mapping = {
            "tech": "102",  # Science & Technology
            "business": "101",  # Business & Professional
            "career": "101",
            "startup": "102",
            "networking": "101"
        }
        return category_mapping.get(category, "102")
```

### Luma Client

**File:** `backend/services/luma_client.py`

```python
"""
Luma (Lu.ma) API Client
https://lu.ma/api-docs
"""

import aiohttp
from typing import List, Dict, Any
from datetime import datetime
import os

class LumaClient:
    BASE_URL = "https://api.lu.ma/public/v1"

    def __init__(self):
        self.api_key = os.getenv("LUMA_API_KEY")
        # Luma might not require API key for public events

    async def search_events(
        self,
        location: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Search for events on Luma

        Note: Luma API documentation may be limited.
        You might need to scrape or use RSS feeds instead.
        """
        # Implementation depends on Luma's actual API
        # Placeholder for now

        # Option 1: If Luma has public API
        params = {
            "location": location,
            "after": start_date.isoformat(),
            "before": end_date.isoformat()
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.BASE_URL}/events",
                params=params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("entries", [])
                else:
                    # Fallback: scrape or use RSS
                    return []
```

---

## Phase 4: Search Service

**File:** `backend/services/event_search_service.py`

```python
"""
Event Search Service
Fast queries against YOUR database (not external APIs)
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from backend.utils.db_auth import db
import logging

logger = logging.getLogger(__name__)


class EventSearchService:
    """
    Search events in internal database
    No external API calls - all data is pre-fetched
    """

    async def search_events(
        self,
        industry: Optional[str] = None,
        location: Optional[str] = None,
        keywords: Optional[str] = None,
        category: Optional[str] = None,
        start_date: Optional[datetime] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Fast event search - queries internal database only

        Args:
            industry: Industry filter (e.g., "Financial Technology")
            location: City name (e.g., "Amsterdam")
            keywords: Free-text search
            category: Event category (e.g., "networking", "conference")
            start_date: Minimum start date (defaults to now)
            limit: Max results to return

        Returns:
            List of event dictionaries
        """
        # Base query - only active, upcoming events
        query = """
            SELECT
                id, title, description, start_date, end_date,
                location_name, location_city, location_country, is_virtual,
                category, tags, industry, organizer, attendee_count,
                registration_url, image_url, source
            FROM events
            WHERE is_active = true
              AND start_date >= COALESCE(%s, NOW())
        """
        params = [start_date or datetime.now()]

        # Add filters dynamically
        if location:
            query += " AND location_city ILIKE %s"
            params.append(f"%{location}%")

        if industry:
            query += " AND industry = %s"
            params.append(industry)

        if category:
            query += " AND category = %s"
            params.append(category)

        if keywords:
            # Full-text search on title + description
            query += " AND to_tsvector('english', title || ' ' || COALESCE(description, '')) @@ plainto_tsquery('english', %s)"
            params.append(keywords)

        # Order by date (soonest first) and limit
        query += " ORDER BY start_date ASC LIMIT %s"
        params.append(limit)

        try:
            results = await db.query(query, *params)
            logger.info(f"Found {len(results)} events matching criteria")
            return results

        except Exception as e:
            logger.error(f"Event search failed: {e}")
            return []

    async def get_upcoming_events(
        self,
        location: str,
        days: int = 30,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get all upcoming events in a location within next N days
        """
        end_date = datetime.now() + timedelta(days=days)

        return await self.search_events(
            location=location,
            start_date=datetime.now(),
            limit=limit
        )
```

---

## Phase 5: Cron Job / Background Worker

**File:** `backend/workers/event_sync_worker.py`

```python
"""
Event Sync Worker
Runs daily at 3 AM to sync events from all external sources
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from backend.services.event_ingestion_service import EventIngestionService
from backend.utils.db_auth import db
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


@scheduler.scheduled_job('cron', hour=3, minute=0)  # Every day at 3 AM
async def sync_events_daily():
    """
    Daily event synchronization job
    1. Fetch new events from all sources
    2. Update existing events
    3. Mark past events as inactive
    """
    logger.info("=" * 50)
    logger.info("Starting daily event sync job...")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")

    try:
        # Step 1: Ingest from all sources
        ingestion_service = EventIngestionService()
        total_ingested = await ingestion_service.ingest_all_sources()

        logger.info(f"✓ Ingested {total_ingested} events")

        # Step 2: Cleanup old events
        # Mark events that ended more than 7 days ago as inactive
        cleanup_query = """
            UPDATE events
            SET is_active = false
            WHERE start_date < NOW() - INTERVAL '7 days'
              AND is_active = true
        """

        result = await db.execute(cleanup_query)
        logger.info(f"✓ Marked {result.rowcount} old events as inactive")

        # Step 3: Log statistics
        stats_query = """
            SELECT
                COUNT(*) as total_active,
                COUNT(DISTINCT source) as source_count,
                COUNT(DISTINCT location_city) as city_count
            FROM events
            WHERE is_active = true
        """

        stats = await db.query_one(stats_query)
        logger.info(f"✓ Database stats: {stats['total_active']} active events from {stats['source_count']} sources across {stats['city_count']} cities")

        logger.info("Event sync job completed successfully!")

    except Exception as e:
        logger.error(f"Event sync job failed: {e}", exc_info=True)

    logger.info("=" * 50)


@scheduler.scheduled_job('cron', hour=0, minute=0)  # Midnight daily
async def generate_event_report():
    """
    Generate daily event statistics report
    """
    logger.info("Generating event statistics report...")

    query = """
        SELECT
            location_city,
            category,
            COUNT(*) as event_count,
            MIN(start_date) as next_event
        FROM events
        WHERE is_active = true
          AND start_date >= NOW()
        GROUP BY location_city, category
        ORDER BY event_count DESC
    """

    stats = await db.query(query)

    logger.info("Event Statistics by Location & Category:")
    for row in stats:
        logger.info(f"  {row['location_city']} - {row['category']}: {row['event_count']} events (next: {row['next_event']})")


def start_event_worker():
    """
    Start the event sync background worker
    Call this from main.py on startup
    """
    logger.info("Starting event sync worker...")
    scheduler.start()
    logger.info("Event sync worker started successfully")
```

**Update `backend/main.py` to start worker:**

```python
# backend/main.py
from backend.workers.event_sync_worker import start_event_worker

@app.on_event("startup")
async def startup():
    # ... existing startup code ...

    # Start event sync worker
    start_event_worker()
    logger.info("✓ Event sync worker started")
```

---

## Phase 6: Workflow Integration

### Add Event Search Node

**File:** `backend/graph/nodes/search/events.py`

```python
"""
Event Search Node
Searches events in internal database (not external APIs)
"""

from backend.graph.state import ConversationState
from backend.services.event_search_service import EventSearchService
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


async def search_events_node(state: ConversationState) -> Dict[str, Any]:
    """
    Search events based on user query

    Queries YOUR database - no external API calls during user conversation!
    """
    logger.info("=== Event Search Node ===")

    # Extract search criteria from normalized fields
    industry = state.get("normalized_fields", {}).get("target_industry")
    location = state.get("normalized_fields", {}).get("location")
    keywords = state.get("raw_extractions", {}).get("keywords")

    logger.info(f"Searching events: industry={industry}, location={location}")

    # Search internal database
    event_service = EventSearchService()
    events = await event_service.search_events(
        industry=industry,
        location=location,
        keywords=keywords,
        limit=10
    )

    logger.info(f"Found {len(events)} events")

    # Format response message
    if events:
        event_count = len(events)
        location_str = location or "your area"
        message = f"Found {event_count} upcoming events in {location_str}! Check out networking opportunities, conferences, and meetups below."
    else:
        message = "I couldn't find any upcoming events matching your criteria. Try broadening your search or checking back later!"

    return {
        "panel_data": {
            "action": "show_events",
            "events": events
        },
        "message": message
    }
```

### Update Extraction Node

**File:** `backend/graph/nodes/extraction.py`

Add "search_events" intent:

```python
# In the intent extraction prompt
INTENTS = [
    "search_companies",
    "search_events",  # NEW
    "share_info",
    "ask_question",
    # ...
]
```

### Update Routing Node

**File:** `backend/graph/nodes/routing.py`

```python
def route_after_routing(state: ConversationState) -> str:
    """Route to appropriate action based on intent"""
    intent = state.get("extracted_fields", {}).get("intent")

    if intent == "search_companies":
        return "search_companies_node"
    elif intent == "search_events":  # NEW
        return "search_events_node"
    elif intent == "share_info":
        return "profile_management_node"
    # ...
```

### Update Workflow Graph

**File:** `backend/graph/workflow_refactored.py`

```python
from backend.graph.nodes.search.events import search_events_node

# Add node to workflow
workflow.add_node("search_events", search_events_node)

# Add edge from routing to events
workflow.add_conditional_edges(
    "routing",
    route_after_routing,
    {
        "search_companies_node": "search_companies",
        "search_events_node": "search_events",  # NEW
        # ...
    }
)

# Events flow to response generation
workflow.add_edge("search_events", "response_generation")
```

---

## Phase 7: Frontend Event Card

**File:** `frontend/components/chat/InlineEventCard.tsx`

```tsx
'use client';

import React from 'react';
import { Calendar, MapPin, Users, ExternalLink, Clock } from 'lucide-react';
import { format, formatDistanceToNow } from 'date-fns';

interface Event {
  id: string;
  title: string;
  description?: string;
  start_date: string;
  end_date?: string;
  location_name?: string;
  location_city?: string;
  is_virtual: boolean;
  category: string;
  tags?: string[];
  organizer?: string;
  attendee_count?: number;
  registration_url: string;
  image_url?: string;
  source: string;
}

interface InlineEventCardProps {
  event: Event;
}

export default function InlineEventCard({ event }: InlineEventCardProps) {
  const startDate = new Date(event.start_date);
  const isUpcoming = startDate > new Date();

  const formatEventDate = () => {
    const dateStr = format(startDate, 'MMM d, yyyy');
    const timeStr = format(startDate, 'h:mm a');
    return { date: dateStr, time: timeStr };
  };

  const { date, time } = formatEventDate();
  const timeUntil = isUpcoming ? formatDistanceToNow(startDate, { addSuffix: true }) : null;

  return (
    <div className="group relative overflow-hidden rounded-2xl border border-gray-200 bg-white shadow-sm hover:shadow-md hover:border-gray-300 transition-all duration-200">
      {/* Event Image (if available) */}
      {event.image_url && (
        <div className="w-full h-40 bg-gray-100 overflow-hidden">
          <img
            src={event.image_url}
            alt={event.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
          />
        </div>
      )}

      {/* Card Content */}
      <div className="p-5">
        {/* Category & Source Badge */}
        <div className="flex items-center gap-2 mb-3">
          {/* Category Badge - Indigo */}
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-indigo-50 text-indigo-700 text-[13px] font-medium border border-indigo-100">
            {event.category}
          </span>

          {/* Virtual Badge */}
          {event.is_virtual && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-purple-50 text-purple-700 text-[13px] font-medium border border-purple-100">
              🌐 Virtual
            </span>
          )}
        </div>

        {/* Event Title */}
        <h3 className="text-xl font-semibold text-gray-900 mb-2 line-clamp-2">
          {event.title}
        </h3>

        {/* Date & Time - Amber */}
        <div className="mb-3 px-3 py-2 rounded-lg bg-amber-50/50 border border-amber-100/50">
          <div className="flex items-center gap-2 text-amber-800">
            <Calendar className="w-4 h-4" />
            <span className="text-[14px] font-medium">{date}</span>
            <Clock className="w-4 h-4 ml-2" />
            <span className="text-[14px] font-medium">{time}</span>
          </div>
          {timeUntil && (
            <p className="text-[13px] text-amber-700 mt-1">{timeUntil}</p>
          )}
        </div>

        {/* Location - Teal */}
        {!event.is_virtual && event.location_city && (
          <div className="mb-3 px-3 py-2 rounded-lg bg-teal-50/50 border border-teal-100/50">
            <div className="flex items-center gap-2 text-teal-800">
              <MapPin className="w-4 h-4" />
              <span className="text-[14px] font-medium">
                {event.location_name || event.location_city}
              </span>
            </div>
          </div>
        )}

        {/* Attendees (if available) */}
        {event.attendee_count && event.attendee_count > 0 && (
          <div className="mb-4 flex items-center gap-2 text-gray-600">
            <Users className="w-4 h-4" />
            <span className="text-[14px]">
              {event.attendee_count} {event.attendee_count === 1 ? 'person' : 'people'} attending
            </span>
          </div>
        )}

        {/* Description */}
        {event.description && (
          <p className="text-[14px] text-gray-700 leading-relaxed mb-4 line-clamp-3">
            {event.description}
          </p>
        )}

        {/* Tags */}
        {event.tags && event.tags.length > 0 && (
          <div className="flex flex-wrap gap-2 mb-4">
            {event.tags.slice(0, 3).map((tag, index) => (
              <span
                key={index}
                className="px-2 py-1 rounded-md bg-gray-100 text-gray-700 text-[12px] font-medium"
              >
                {tag}
              </span>
            ))}
          </div>
        )}

        {/* RSVP Button */}
        <a
          href={event.registration_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-[14px] font-semibold hover:bg-blue-700 transition-colors"
        >
          <span>RSVP & Learn More</span>
          <ExternalLink className="w-4 h-4" />
        </a>

        {/* Source Attribution */}
        <p className="mt-3 text-[12px] text-gray-500">
          via {event.source === 'eventbrite' ? 'Eventbrite' : event.source === 'luma' ? 'Luma' : event.source}
        </p>
      </div>
    </div>
  );
}
```

---

## Phase 8: Environment Variables

**File:** `backend/.env`

```env
# Event API Keys
EVENTBRITE_API_KEY=your_eventbrite_oauth_token_here
LUMA_API_KEY=your_luma_api_key_here  # If required

# Existing variables
GOOGLE_API_KEY=...
SUPABASE_URL=...
```

**Get API Keys:**

1. **Eventbrite**: https://www.eventbrite.com/platform/api
   - Create app → Get OAuth token
   - Free tier: 1000 requests/day

2. **Luma**: https://lu.ma/api-docs
   - May not require API key for public events
   - Check their documentation

---

## Testing

### Manual Test Script

**File:** `test_event_ingestion.sh`

```bash
#!/bin/bash

echo "=== Testing Event Ingestion ==="

# 1. Test Eventbrite client
cd backend
source venv/bin/activate

python -c "
import asyncio
from services.eventbrite_client import EventbriteClient
from datetime import datetime, timedelta

async def test():
    client = EventbriteClient()
    events = await client.search_events(
        location='Amsterdam',
        category='tech',
        start_date=datetime.now(),
        end_date=datetime.now() + timedelta(days=30)
    )
    print(f'Found {len(events)} events from Eventbrite')
    if events:
        print(f'First event: {events[0][\"name\"][\"text\"]}')

asyncio.run(test())
"

# 2. Run full ingestion
python -c "
import asyncio
from services.event_ingestion_service import EventIngestionService

async def test():
    service = EventIngestionService()
    total = await service.ingest_all_sources()
    print(f'Total events ingested: {total}')

asyncio.run(test())
"

# 3. Test search
python -c "
import asyncio
from services.event_search_service import EventSearchService

async def test():
    service = EventSearchService()
    events = await service.search_events(location='Amsterdam', limit=5)
    print(f'Found {len(events)} events in database')
    for event in events:
        print(f'  - {event[\"title\"]} ({event[\"start_date\"]})')

asyncio.run(test())
"

echo "=== Test Complete ==="
```

---

## Deployment Checklist

- [ ] Create events table in Supabase
- [ ] Add Eventbrite API key to environment
- [ ] Deploy ingestion service code
- [ ] Set up cron job (daily at 3 AM)
- [ ] Run initial ingestion manually
- [ ] Verify events appear in database
- [ ] Test search via API endpoint
- [ ] Deploy frontend event card component
- [ ] Monitor for API errors/rate limits

---

## Future Enhancements

### Phase 2 (Week 2-4):
- Add Meetup API integration
- Add manual event curation (high-quality conferences)
- Event recommendations based on user profile
- Save/bookmark events

### Phase 3 (Month 2):
- Calendar integration (Google Calendar, iCal)
- Event reminders via email
- RSVP tracking
- Company matching (which companies are at this event?)

### Phase 4 (Month 3):
- Event analytics (popular events, attendance trends)
- Personalized event feed
- Event series detection
- Post-event networking follow-up

---

## Cost Estimates

| Service | Free Tier | Cost After Limit |
|---------|-----------|------------------|
| **Eventbrite** | 1000 requests/day | Contact sales |
| **Luma** | Unknown (likely free for public) | TBD |
| **Database Storage** | ~1MB per 1000 events | Negligible |
| **Background Worker** | Free (runs on your server) | - |

**Expected monthly costs:** $0-10 if staying within free tiers

---

## Maintenance

**Daily (Automated):**
- Event sync runs at 3 AM
- Old events cleanup
- Statistics report

**Weekly (Manual):**
- Review event quality
- Check for API errors in logs
- Monitor database size

**Monthly (Manual):**
- Review user engagement with events
- Add new event sources if needed
- Update filtering rules

---

## Conclusion

This event aggregation layer provides:

✅ **Fast user experience** - no waiting for external APIs
✅ **Cost-effective** - minimal API calls (daily batch, not per query)
✅ **Scalable** - easy to add new sources
✅ **High quality** - filter spam during ingestion
✅ **Enrichment ready** - add your own data to events

**Start with Eventbrite only, Amsterdam + Berlin**, then expand based on user demand.

---

**Total Implementation Time:** 4-5 hours
**Maintenance Time:** ~1 hour/month
**Value to Users:** High (networking opportunities + job hunting)

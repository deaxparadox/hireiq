# backend/utils/behavioral_analysis.py
"""
Behavioral Analysis Engine for Cross-Session Personalization
Implements comprehensive user behavior pattern recognition and analysis
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from utils.db_auth import (
    get_user_interaction_history, 
    get_user_search_patterns,
    get_user_industry_patterns,
    get_user_engagement_metrics,
    is_database_available
)

logger = logging.getLogger(__name__)

class UserBehaviorAnalyzer:
    """
    Analyzes user behavior patterns for enhanced personalization
    
    Features:
    - Cross-session pattern recognition
    - Industry interest analysis
    - Search behavior classification
    - Career progression detection
    - Engagement pattern analysis
    """
    
    def __init__(self):
        self.behavior_cache = {}
        self.cache_ttl = 3600  # 1 hour cache
    
    async def analyze_user_patterns(self, user_id: str) -> Dict[str, Any]:
        """
        Comprehensive user behavior analysis
        
        Returns:
        - Search patterns and preferences
        - Industry interest analysis
        - Exploration vs focused behavior
        - Career progression signals
        - Engagement metrics
        """
        
        if not user_id or not is_database_available():
            return {"patterns": {}, "available": False}
        
        # Check cache first
        cache_key = f"patterns_{user_id}"
        if self._is_cache_valid(cache_key):
            logger.info(f"Using cached behavioral patterns for user {user_id}")
            return self.behavior_cache[cache_key]["data"]
        
        try:
            logger.info(f"Analyzing behavioral patterns for user {user_id}")
            
            # Get interaction history
            interactions = await get_user_interaction_history(user_id, limit=100)
            
            if not interactions:
                return {"patterns": {}, "available": True, "interactions": 0}
            
            # Parallel analysis of different pattern types
            patterns = await self._analyze_patterns_comprehensive(user_id, interactions)
            
            result = {
                "patterns": patterns,
                "available": True,
                "interactions": len(interactions),
                "analysis_timestamp": datetime.now().isoformat()
            }
            
            # Cache the result
            self._cache_result(cache_key, result)
            
            logger.info(f"Analyzed {len(interactions)} interactions for user {user_id}")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to analyze user patterns for {user_id}: {e}")
            return {"patterns": {}, "available": False, "error": str(e)}
    
    async def _analyze_patterns_comprehensive(self, user_id: str, interactions: List[Dict]) -> Dict[str, Any]:
        """Comprehensive pattern analysis"""
        
        patterns = {}
        
        # Search behavior analysis
        patterns["search_patterns"] = await self._analyze_search_behavior(user_id, interactions)
        
        # Industry interest patterns
        patterns["industry_interests"] = await self._analyze_industry_interests(user_id)
        
        # Exploration vs focused behavior
        patterns["exploration_behavior"] = self._analyze_exploration_behavior(interactions)
        
        # Career progression signals
        patterns["career_progression"] = self._analyze_career_signals(interactions)
        
        # Engagement patterns
        patterns["engagement_metrics"] = await self._analyze_engagement_patterns(user_id)
        
        # Cross-session consistency
        patterns["consistency_analysis"] = self._analyze_consistency(interactions)
        
        # Temporal patterns
        patterns["temporal_patterns"] = self._analyze_temporal_behavior(interactions)
        
        return patterns
    
    async def _analyze_search_behavior(self, user_id: str, interactions: List[Dict]) -> Dict[str, Any]:
        """Analyze search patterns and behavior"""
        
        search_patterns = await get_user_search_patterns(user_id, days=30)
        
        search_interactions = [
            i for i in interactions 
            if i.get('intent') in ['search_companies', 'refine_search', 'get_more_results']
        ]
        
        if not search_interactions:
            return {"frequency": 0, "patterns": {}}
        
        # Analyze search refinement patterns
        refinement_count = sum(1 for i in search_interactions if i.get('intent') == 'refine_search')
        continuation_count = sum(1 for i in search_interactions if i.get('intent') == 'get_more_results')
        
        # Analyze search success patterns
        successful_searches = sum(
            1 for i in search_interactions 
            if i.get('companies_returned', 0) > 0
        )
        
        search_behavior = {
            "total_searches": len(search_interactions),
            "search_frequency": search_patterns.get("search_frequency", 0),
            "avg_companies_per_search": search_patterns.get("avg_companies_per_search", 0),
            "avg_confidence": search_patterns.get("avg_confidence", 0),
            "refinement_ratio": refinement_count / max(len(search_interactions), 1),
            "continuation_ratio": continuation_count / max(len(search_interactions), 1),
            "success_rate": successful_searches / max(len(search_interactions), 1),
            "search_style": self._classify_search_style(refinement_count, continuation_count, len(search_interactions))
        }
        
        return search_behavior
    
    async def _analyze_industry_interests(self, user_id: str) -> Dict[str, Any]:
        """Analyze industry interest patterns"""
        
        industry_patterns = await get_user_industry_patterns(user_id, days=30)
        
        if industry_patterns.get("error"):
            return {"primary_interest": None, "diversity": 0}
        
        mentions = industry_patterns.get("industry_mentions", {})
        primary = industry_patterns.get("primary_interest")
        diversity = industry_patterns.get("interest_diversity", 0)
        
        # Calculate interest consistency
        total_mentions = sum(mentions.values())
        consistency_score = mentions.get(primary, 0) / max(total_mentions, 1) if primary else 0
        
        # Classify interest pattern
        if consistency_score >= 0.7:
            interest_type = "focused"
        elif consistency_score >= 0.4:
            interest_type = "primary_with_exploration"
        else:
            interest_type = "broad_explorer"
        
        return {
            "primary_interest": primary,
            "interest_diversity": diversity,
            "consistency_score": consistency_score,
            "interest_type": interest_type,
            "industry_mentions": mentions,
            "total_interactions": industry_patterns.get("total_interactions", 0)
        }
    
    def _analyze_exploration_behavior(self, interactions: List[Dict]) -> Dict[str, Any]:
        """Analyze exploration vs focused behavior patterns"""
        
        share_info_count = sum(1 for i in interactions if i.get('intent') == 'share_info')
        search_count = sum(1 for i in interactions if i.get('intent') in ['search_companies', 'refine_search'])
        question_count = sum(1 for i in interactions if i.get('intent') == 'ask_question')
        
        total_interactions = len(interactions)
        
        if total_interactions == 0:
            return {"behavior_type": "unknown", "exploration_ratio": 0}
        
        exploration_ratio = search_count / total_interactions
        info_sharing_ratio = share_info_count / total_interactions
        question_ratio = question_count / total_interactions
        
        # Classify behavior type
        behavior_type = self._classify_behavior_type(
            exploration_ratio, info_sharing_ratio, question_ratio
        )
        
        # Session depth analysis
        sessions = self._group_by_session(interactions)
        avg_session_depth = sum(len(session) for session in sessions.values()) / max(len(sessions), 1)
        
        return {
            "behavior_type": behavior_type,
            "exploration_ratio": exploration_ratio,
            "info_sharing_ratio": info_sharing_ratio,
            "question_ratio": question_ratio,
            "avg_session_depth": avg_session_depth,
            "session_count": len(sessions),
            "behavior_confidence": self._calculate_behavior_confidence(
                exploration_ratio, info_sharing_ratio, total_interactions
            )
        }
    
    def _analyze_career_signals(self, interactions: List[Dict]) -> Dict[str, Any]:
        """Detect career transition or progression signals"""
        
        career_keywords = {
            "transition": ["changing", "switching", "transition", "new field", "career change", "pivot"],
            "advancement": ["senior", "lead", "manager", "director", "promotion", "advance"],
            "learning": ["learning", "studying", "course", "certification", "skill", "training"],
            "job_search": ["looking for", "hiring", "opportunity", "position", "job", "role"]
        }
        
        signals = {}
        recent_signals = []
        
        for signal_type, keywords in career_keywords.items():
            count = 0
            for interaction in interactions:
                message = interaction.get('user_message', '').lower()
                if any(keyword in message for keyword in keywords):
                    count += 1
                    if interaction.get('timestamp'):
                        recent_signals.append({
                            "type": signal_type,
                            "timestamp": interaction['timestamp'],
                            "message_snippet": message[:100]
                        })
            signals[signal_type] = count
        
        # Determine primary signal
        primary_signal = max(signals, key=signals.get) if any(signals.values()) else "stable"
        
        # Analyze temporal progression
        recent_signals.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return {
            "signals": signals,
            "primary_signal": primary_signal,
            "career_stage": self._infer_career_stage(signals),
            "recent_signals": recent_signals[:5],
            "signal_strength": sum(signals.values()) / max(len(interactions), 1)
        }
    
    async def _analyze_engagement_patterns(self, user_id: str) -> Dict[str, Any]:
        """Analyze user engagement patterns"""
        
        metrics = await get_user_engagement_metrics(user_id)
        
        if metrics.get("error"):
            return {"engagement_level": "unknown", "patterns": {}}
        
        # Calculate engagement scores
        session_quality = min(metrics.get("avg_session_length", 0) / 10, 1.0)  # Normalize to 0-1
        search_success = metrics.get("search_success_rate", 0)
        interaction_frequency = min(metrics.get("total_interactions", 0) / 50, 1.0)  # Normalize
        
        overall_engagement = (session_quality + search_success + interaction_frequency) / 3
        
        # Classify engagement level
        if overall_engagement >= 0.7:
            engagement_level = "high"
        elif overall_engagement >= 0.4:
            engagement_level = "medium"
        else:
            engagement_level = "low"
        
        return {
            "engagement_level": engagement_level,
            "overall_score": overall_engagement,
            "session_quality": session_quality,
            "search_success_rate": search_success,
            "interaction_frequency": interaction_frequency,
            "total_sessions": metrics.get("total_sessions", 0),
            "total_interactions": metrics.get("total_interactions", 0),
            "last_activity": metrics.get("last_activity")
        }
    
    def _analyze_consistency(self, interactions: List[Dict]) -> Dict[str, Any]:
        """Analyze cross-session consistency"""
        
        sessions = self._group_by_session(interactions)
        
        if len(sessions) < 2:
            return {"consistency_score": 1.0, "pattern": "insufficient_data"}
        
        # Analyze intent consistency across sessions
        session_intents = {}
        for session_id, session_interactions in sessions.items():
            intents = [i.get('intent') for i in session_interactions]
            session_intents[session_id] = intents
        
        # Calculate consistency metrics
        all_intents = [intent for intents in session_intents.values() for intent in intents]
        intent_variety = len(set(all_intents))
        total_intents = len(all_intents)
        
        consistency_score = 1 - (intent_variety / max(total_intents, 1))
        
        return {
            "consistency_score": consistency_score,
            "session_count": len(sessions),
            "intent_variety": intent_variety,
            "pattern": "consistent" if consistency_score >= 0.6 else "variable"
        }
    
    def _analyze_temporal_behavior(self, interactions: List[Dict]) -> Dict[str, Any]:
        """Analyze temporal behavior patterns"""
        
        if not interactions:
            return {"pattern": "no_data"}
        
        # Parse timestamps and analyze patterns
        timestamps = []
        for interaction in interactions:
            timestamp_str = interaction.get('timestamp')
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    timestamps.append(timestamp)
                except:
                    continue
        
        if len(timestamps) < 3:
            return {"pattern": "insufficient_data"}
        
        # Analyze session timing
        timestamps.sort()
        session_gaps = []
        
        for i in range(1, len(timestamps)):
            gap = (timestamps[i] - timestamps[i-1]).total_seconds() / 3600  # hours
            session_gaps.append(gap)
        
        # Classify temporal pattern
        avg_gap = sum(session_gaps) / len(session_gaps)
        
        if avg_gap < 0.5:  # Less than 30 minutes
            pattern = "intensive_session"
        elif avg_gap < 24:  # Same day
            pattern = "same_day_usage"
        elif avg_gap < 168:  # Within a week
            pattern = "regular_weekly"
        else:
            pattern = "sporadic_usage"
        
        return {
            "pattern": pattern,
            "avg_session_gap_hours": avg_gap,
            "total_timespan_days": (timestamps[-1] - timestamps[0]).days,
            "interaction_frequency": len(timestamps) / max((timestamps[-1] - timestamps[0]).days, 1)
        }
    
    # Helper methods
    
    def _classify_search_style(self, refinements: int, continuations: int, total: int) -> str:
        """Classify user's search style"""
        if total == 0:
            return "unknown"
        
        refinement_ratio = refinements / total
        continuation_ratio = continuations / total
        
        if refinement_ratio >= 0.3:
            return "refiner"  # Likes to iterate and improve searches
        elif continuation_ratio >= 0.4:
            return "explorer"  # Likes to see many options
        else:
            return "focused"  # Direct searches, fewer iterations
    
    def _classify_behavior_type(self, exploration_ratio: float, info_ratio: float, question_ratio: float) -> str:
        """Classify overall user behavior type"""
        
        if exploration_ratio >= 0.7:
            return "explorer"  # High search, low profile sharing
        elif info_ratio >= 0.3:
            return "sharer"    # High profile sharing
        elif question_ratio >= 0.3:
            return "inquirer"  # Asks many questions
        elif exploration_ratio >= 0.4:
            return "balanced"  # Mix of behaviors
        else:
            return "focused"   # Direct, goal-oriented
    
    def _calculate_behavior_confidence(self, exploration_ratio: float, info_ratio: float, total_interactions: int) -> float:
        """Calculate confidence in behavior classification"""
        
        # More interactions = higher confidence
        interaction_confidence = min(total_interactions / 10, 1.0)
        
        # Clear patterns = higher confidence
        pattern_clarity = max(exploration_ratio, info_ratio)
        
        return (interaction_confidence + pattern_clarity) / 2
    
    def _infer_career_stage(self, signals: Dict[str, int]) -> str:
        """Infer career stage from signals"""
        
        total_signals = sum(signals.values())
        
        if total_signals == 0:
            return "stable"
        
        if signals.get("transition", 0) >= 2:
            return "transitioning"
        elif signals.get("advancement", 0) >= 2:
            return "advancing" 
        elif signals.get("learning", 0) >= 3:
            return "developing"
        elif signals.get("job_search", 0) >= 2:
            return "job_searching"
        else:
            return "exploring"
    
    def _group_by_session(self, interactions: List[Dict]) -> Dict[str, List[Dict]]:
        """Group interactions by session/thread_id"""
        
        sessions = {}
        for interaction in interactions:
            thread_id = interaction.get('thread_id', 'unknown')
            if thread_id not in sessions:
                sessions[thread_id] = []
            sessions[thread_id].append(interaction)
        
        return sessions
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """Check if cached data is still valid"""
        
        if cache_key not in self.behavior_cache:
            return False
        
        cache_entry = self.behavior_cache[cache_key]
        age = datetime.now().timestamp() - cache_entry["timestamp"]
        
        return age < self.cache_ttl
    
    def _cache_result(self, cache_key: str, data: Dict[str, Any]):
        """Cache analysis result"""
        
        self.behavior_cache[cache_key] = {
            "data": data,
            "timestamp": datetime.now().timestamp()
        }
        
        # Clean old cache entries
        current_time = datetime.now().timestamp()
        keys_to_remove = [
            key for key, entry in self.behavior_cache.items()
            if current_time - entry["timestamp"] > self.cache_ttl
        ]
        
        for key in keys_to_remove:
            del self.behavior_cache[key]

# Global analyzer instance
behavior_analyzer = UserBehaviorAnalyzer()

# Convenience functions for easy usage
async def analyze_user_behavior(user_id: str) -> Dict[str, Any]:
    """Analyze user behavior patterns"""
    return await behavior_analyzer.analyze_user_patterns(user_id)

async def get_user_behavior_insights(user_id: str) -> Dict[str, Any]:
    """Get simplified behavior insights for decision making"""
    
    patterns = await behavior_analyzer.analyze_user_patterns(user_id)
    
    if not patterns.get("available"):
        return {"available": False}
    
    behavior_patterns = patterns.get("patterns", {})
    
    # Extract key insights for decision making
    insights = {
        "available": True,
        "user_type": behavior_patterns.get("exploration_behavior", {}).get("behavior_type", "unknown"),
        "primary_industry": behavior_patterns.get("industry_interests", {}).get("primary_interest"),
        "engagement_level": behavior_patterns.get("engagement_metrics", {}).get("engagement_level", "unknown"),
        "career_stage": behavior_patterns.get("career_progression", {}).get("career_stage", "stable"),
        "search_style": behavior_patterns.get("search_patterns", {}).get("search_style", "unknown"),
        "consistency_score": behavior_patterns.get("consistency_analysis", {}).get("consistency_score", 0),
        "interaction_count": patterns.get("interactions", 0)
    }
    
    return insights
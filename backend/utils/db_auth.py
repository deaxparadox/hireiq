# backend/utils/db_auth.py
"""
Database authentication helpers for user management and session association
ENHANCED: Now handles all 27+ profile fields from expanded schema
FIXED: Removed email field, fixed current_role -> user_role mapping
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from supabase import create_client, Client
from config.settings import settings

logger = logging.getLogger(__name__)

class DatabaseAuthManager:
    """Manages authentication-related database operations (ENHANCED for expanded schema)"""
    
    def __init__(self):
        self.supabase: Optional[Client] = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Supabase client (PRESERVED)"""
        try:
            print(f"🔍 DEBUG DB: Initializing Supabase client...")
            print(f"🔍 DEBUG DB: Supabase URL: {settings.supabase_url[:30]}..." if settings.supabase_url else "None")
            print(f"🔍 DEBUG DB: Supabase Key: {'✓ Set' if settings.backend_database_key else '✗ Missing'}")
            
            if settings.supabase_url and settings.supabase_key:
                self.supabase = create_client(settings.supabase_url, settings.backend_database_key)
                print("✅ DB: Supabase client initialized for auth operations")
                logger.info("Supabase client initialized for auth operations")
            else:
                print("❌ DB: Supabase credentials not available - auth operations will be skipped")
                logger.warning("Supabase credentials not available - auth operations will be skipped")
        except Exception as e:
            print(f"❌ DB: Failed to initialize Supabase client: {e}")
            logger.error(f"Failed to initialize Supabase client: {e}")
    
    async def migrate_anonymous_session(self, thread_id: str, user_id: str) -> bool:
        """Migrate an anonymous session to an authenticated user (PRESERVED)"""
        print(f"🔄 DB: migrate_anonymous_session called: {thread_id} -> {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: Skipping session migration - no Supabase client")
            logger.warning(f"Skipping session migration - no Supabase client")
            return False
        
        try:
            print(f"🔄 DB: Migrating session {thread_id} to user {user_id}")
            logger.info(f"Migrating session {thread_id} to user {user_id}")
            
            # Call the database function we created in the migration
            result = self.supabase.rpc('migrate_anonymous_session', {
                'p_thread_id': thread_id,
                'p_user_id': user_id
            }).execute()
            
            print(f"🔍 DB: Migration result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Successfully migrated session {thread_id}")
                logger.info(f"Successfully migrated session {thread_id}")
                return True
            else:
                print(f"⚠️ DB: Session {thread_id} not found or already associated")
                logger.warning(f"Session {thread_id} not found or already associated")
                return False
                
        except Exception as e:
            print(f"❌ DB: Failed to migrate session {thread_id}: {e}")
            logger.error(f"Failed to migrate session {thread_id}: {e}")
            return False
    
    async def create_user_session(self, thread_id: str, user_id: str) -> bool:
        """Create a new authenticated user session (PRESERVED)"""
        print(f"📝 DB: create_user_session called: {thread_id} for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: Skipping session creation - no Supabase client")
            logger.warning(f"Skipping session creation - no Supabase client")
            return False
        
        try:
            print(f"📝 DB: Creating session {thread_id} for user {user_id}")
            logger.info(f"Creating session {thread_id} for user {user_id}")
            
            session_data = {
                'thread_id': thread_id,
                'user_id': user_id,
                'is_anonymous': False,
                'migrated_from_anonymous': False,
                'started_at': datetime.utcnow().isoformat(),
                'last_activity': datetime.utcnow().isoformat()
            }
            
            print(f"🔍 DB: Session data: {session_data}")
            
            result = self.supabase.table('conversation_sessions').insert(session_data).execute()
            
            print(f"🔍 DB: Insert result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Successfully created session {thread_id}")
                logger.info(f"Successfully created session {thread_id}")
                return True
            else:
                print(f"❌ DB: Failed to create session {thread_id} - no data returned")
                logger.error(f"Failed to create session {thread_id}")
                return False
                
        except Exception as e:
            print(f"❌ DB: Failed to create session {thread_id}: {e}")
            logger.error(f"Failed to create session {thread_id}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user profile from database (PRESERVED)"""
        print(f"🔍 DB: get_user_profile called for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for profile fetch")
            return None
        
        try:
            result = self.supabase.table('user_profiles').select('*').eq('user_id', user_id).execute()
            
            print(f"🔍 DB: Profile query result: {result.data}")
            
            if result.data and len(result.data) > 0:
                print(f"✅ DB: Found profile for user {user_id}")
                return result.data[0]
            else:
                print(f"⚠️ DB: No profile found for user {user_id}")
                return None
                
        except Exception as e:
            print(f"❌ DB: Failed to get user profile {user_id}: {e}")
            logger.error(f"Failed to get user profile {user_id}: {e}")
            return None
    
    async def upsert_user_profile(self, user_id: str, email: str, profile_data: Dict[str, Any]) -> bool:
        """
        FIXED: Removed email field from database insert, fixed field mappings
        Create or update user profile with ALL 27+ fields support
        """
        print(f"🔄 DB: upsert_user_profile called for {email}")
        print(f"🔍 DB: Profile data keys: {list(profile_data.keys())}")
        print(f"🔍 DB: Profile data sample: {dict(list(profile_data.items())[:5])}")
        
        if not self.supabase:
            print(f"❌ DB: Skipping profile sync - no Supabase client")
            logger.warning(f"Skipping profile sync - no Supabase client")
            return False
        
        try:
            print(f"🔄 DB: Syncing expanded profile for user {email}")
            logger.info(f"Syncing expanded profile for user {email}")
            
            # FIXED: Map fields correctly to database schema
            # NOTE: 'email' field REMOVED - it doesn't exist in user_profiles table
            # FIXED: 'current_role' mapped to 'user_role' as per DB schema
            db_profile_data = {
                'user_id': user_id,  # Always include user_id
                # NO EMAIL FIELD - removed as it doesn't exist in table
                
                # Basic Profile Information
                'name': profile_data.get('name'),
                'current_role': profile_data.get('current_role'),  # FIXED: Keep as current_role - this is the actual DB column name
                'career_goal': profile_data.get('career_goal'),
                'years_experience': profile_data.get('years_experience'),
                'education': profile_data.get('education'),
                'current_company': profile_data.get('current_company'),
                
                # Skills and Experience
                'skills': profile_data.get('skills', []),
                'certifications': profile_data.get('certifications'),
                'languages': profile_data.get('languages'),
                'project_experience': profile_data.get('project_experience'),
                
                # Work Preferences and Targets
                'location': profile_data.get('location'),
                'work_preferences': profile_data.get('work_preferences'),
                'target_industry': profile_data.get('target_industry'),
                'target_company_type': profile_data.get('target_company_type'),
                'target_company': profile_data.get('target_company'),
                'target_role': profile_data.get('target_role'),
                
                # Personality and Style Fields
                'communication_style': profile_data.get('communication_style'),
                'teamwork_leadership': profile_data.get('teamwork_leadership'),
                'adaptability_creativity': profile_data.get('adaptability_creativity'),
                'personality_type': profile_data.get('personality_type'),
                
                # Personal Information
                'interests_hobbies': profile_data.get('interests_hobbies'),
                'achievements': profile_data.get('achievements'),
                
                # Portfolio and Published Works
                'portfolio_links': profile_data.get('portfolio_links', []),
                'published_works': profile_data.get('published_works', []),
                
                # Additional fields from extended schema
                'problem_solving_approach': profile_data.get('problem_solving_approach'),
                'work_style': profile_data.get('work_style'),
                'motivation_drivers': profile_data.get('motivation_drivers'),
                'references': profile_data.get('references')
            }
            
            # Define ENUM mappings for constrained fields based on database schema
            ENUM_MAPPINGS = {
                'work_preferences': {
                    'remote': 'remote',
                    'hybrid': 'hybrid', 
                    'onsite': 'onsite',
                    'office': 'onsite',
                    'cross-functional': 'hybrid',  # Map free-form to valid value
                    'cross-functional environments': 'hybrid',
                    'flexible': 'hybrid',
                    'default': 'hybrid'
                },
                'teamwork_leadership': {
                    'team_player': 'team_player',
                    'independent': 'independent',
                    'collaborative': 'team_player',  # Map to valid value
                    'collaborative team leader': 'team_player',
                    'leader': 'team_player',
                    'default': 'team_player'
                },
                'communication_style': {
                    'direct': 'direct',
                    'diplomatic': 'direct',  # Map to closest valid value
                    'assertive': 'direct',
                    'collaborative': 'direct',
                    'default': 'direct'
                },
                'adaptability_creativity': {
                    'highly_adaptable': 'highly_adaptable',
                    'moderate': 'moderate',
                    'structured': 'structured',
                    'default': 'moderate'
                }
            }
            
            # Clean the data - remove None values but keep empty strings and empty arrays
            cleaned_profile_data = {}
            for key, value in db_profile_data.items():
                if value is not None:
                    # Handle ENUM fields with mapping
                    if key in ENUM_MAPPINGS:
                        if isinstance(value, str):
                            # Try to map the value to a valid ENUM
                            mapped_value = ENUM_MAPPINGS[key].get(value.lower(), ENUM_MAPPINGS[key]['default'])
                            cleaned_profile_data[key] = mapped_value
                            if value.lower() not in ENUM_MAPPINGS[key]:
                                print(f"⚠️ DB: Mapped '{value}' to '{mapped_value}' for {key}")
                        else:
                            cleaned_profile_data[key] = ENUM_MAPPINGS[key]['default']
                    # Special handling for array fields
                    elif key in ['skills', 'languages', 'portfolio_links', 'published_works', 'certifications']:
                        if isinstance(value, list):
                            # Clean each item in the list
                            clean_items = []
                            for item in value:
                                # Remove verbose LLM output patterns
                                clean_item = str(item).strip()
                                if '**Normalized Value:**' in clean_item:
                                    # Extract the actual value after the marker
                                    parts = clean_item.split('"')
                                    if len(parts) >= 2:
                                        clean_item = parts[1]
                                    else:
                                        clean_item = clean_item.replace('**Normalized Value:**', '').strip()
                                # Remove markdown formatting
                                clean_item = clean_item.replace('**', '').replace('*', '').strip()
                                if clean_item and clean_item not in ['', 'None', 'null']:
                                    clean_items.append(clean_item)
                            cleaned_profile_data[key] = clean_items
                        elif isinstance(value, str) and value.strip():
                            # Convert comma-separated string to array for consistency
                            clean_items = []
                            for item in value.split(','):
                                clean_item = item.strip()
                                # Remove verbose patterns
                                if '**Normalized Value:**' in clean_item:
                                    parts = clean_item.split('"')
                                    if len(parts) >= 2:
                                        clean_item = parts[1]
                                clean_item = clean_item.replace('**', '').replace('*', '').strip()
                                if clean_item:
                                    clean_items.append(clean_item)
                            cleaned_profile_data[key] = clean_items
                        else:
                            cleaned_profile_data[key] = []  # Empty array for list fields
                    else:
                        cleaned_profile_data[key] = value
            
            print(f"🔍 DB: Cleaned profile data ({len(cleaned_profile_data)} fields): {list(cleaned_profile_data.keys())}")
            
            # FIXED: Use direct upsert instead of RPC function
            # First, check if profile exists
            existing = self.supabase.table('user_profiles').select('user_id').eq('user_id', user_id).execute()
            
            if existing.data and len(existing.data) > 0:
                # Update existing profile
                print(f"🔄 DB: Updating existing profile for {email}")
                result = self.supabase.table('user_profiles').update(
                    cleaned_profile_data
                ).eq('user_id', user_id).execute()
            else:
                # Insert new profile
                print(f"🔄 DB: Creating new profile for {email}")
                result = self.supabase.table('user_profiles').insert(
                    cleaned_profile_data
                ).execute()
            
            print(f"🔍 DB: Upsert result: {result.data}")
            
            if result.data and len(result.data) > 0:
                print(f"✅ DB: Successfully synced expanded profile for {email}")
                print(f"   - Fields updated: {len(cleaned_profile_data)}")
                logger.info(f"Successfully synced expanded profile for {email} with {len(cleaned_profile_data)} fields")
                return True
            else:
                print(f"❌ DB: Failed to sync profile for {email} - no data returned")
                logger.error(f"Failed to sync profile for {email}")
                return False
                
        except Exception as e:
            print(f"❌ DB: Failed to sync expanded profile for {email}: {e}")
            logger.error(f"Failed to sync expanded profile for {email}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def get_user_conversations(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get user's recent conversations (PRESERVED)"""
        print(f"🔍 DB: get_user_conversations called for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for conversations fetch")
            return []
        
        try:
            result = self.supabase.table('conversation_sessions')\
                .select('thread_id, started_at, last_activity, total_turns')\
                .eq('user_id', user_id)\
                .order('last_activity', desc=True)\
                .limit(limit)\
                .execute()
            
            print(f"🔍 DB: Conversations result: {result.data}")
            return result.data if result.data else []
            
        except Exception as e:
            print(f"❌ DB: Failed to get conversations for user {user_id}: {e}")
            logger.error(f"Failed to get conversations for user {user_id}: {e}")
            return []
    
    async def associate_interaction_with_user(self, thread_id: str, user_id: str) -> bool:
        """Associate existing interaction logs with a user (PRESERVED)"""
        print(f"🔗 DB: associate_interaction_with_user called: {thread_id} -> {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction association")
            return False
        
        try:
            # Update interaction logs that don't have a user_id
            result = self.supabase.table('interaction_logs')\
                .update({'user_id': user_id})\
                .eq('thread_id', thread_id)\
                .is_('user_id', 'null')\
                .execute()
            
            print(f"🔍 DB: Association result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Associated {len(result.data)} interactions with user {user_id}")
                logger.info(f"Associated {len(result.data)} interactions with user {user_id}")
                return True
            else:
                print(f"⚠️ DB: No unassociated interactions found for thread {thread_id}")
                logger.info(f"No unassociated interactions found for thread {thread_id}")
                return True  # Not an error
                
        except Exception as e:
            print(f"❌ DB: Failed to associate interactions: {e}")
            logger.error(f"Failed to associate interactions: {e}")
            return False
    
    async def create_interaction_log(self, interaction_data: Dict[str, Any]) -> bool:
        """Create an interaction log entry (PRESERVED)"""
        print(f"📝 DB: create_interaction_log called")
        print(f"🔍 DB: Interaction data: {interaction_data}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction log")
            return False
        
        try:
            result = self.supabase.table('interaction_logs').insert(interaction_data).execute()
            
            print(f"🔍 DB: Interaction log result: {result.data}")
            
            if result.data:
                print(f"✅ DB: Created interaction log")
                return True
            else:
                print(f"❌ DB: Failed to create interaction log")
                return False
            
        except Exception as e:
            print(f"❌ DB: Failed to create interaction log: {e}")
            logger.error(f"Failed to create interaction log: {e}")
            return False
    
    async def update_conversation_session(
        self, 
        thread_id: str, 
        updates: Dict[str, Any]
    ) -> bool:
        """Update conversation session with rich context data"""
        print(f"🔄 DB: update_conversation_session called for {thread_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for session update")
            return False
        
        try:
            # Prepare update data with proper field handling
            update_data = {}
            
            # Handle JSONB fields
            if 'user_profile' in updates and updates['user_profile']:
                update_data['user_profile'] = updates['user_profile']
            
            if 'conversation_context' in updates and updates['conversation_context']:
                update_data['conversation_context'] = updates['conversation_context']
            
            # Handle string fields
            for field in ['first_message', 'last_message_preview', 'conversation_summary', 'conversation_title']:
                if field in updates and updates[field]:
                    update_data[field] = updates[field]
            
            # Handle numeric fields
            for field in ['total_turns', 'successful_turns', 'searches_performed', 'companies_explored', 'message_count']:
                if field in updates and updates[field] is not None:
                    update_data[field] = updates[field]
            
            # Handle boolean fields
            for field in ['has_companies', 'is_pinned']:
                if field in updates and updates[field] is not None:
                    update_data[field] = updates[field]
            
            # Always update last_activity
            update_data['last_activity'] = datetime.utcnow().isoformat()
            
            print(f"🔍 DB: Updating session {thread_id} with {len(update_data)} fields")
            print(f"🔍 DB: Update fields: {list(update_data.keys())}")
            
            result = self.supabase.table('conversation_sessions')\
                .update(update_data)\
                .eq('thread_id', thread_id)\
                .execute()
            
            if result.data:
                print(f"✅ DB: Successfully updated session {thread_id}")
                return True
            else:
                print(f"❌ DB: Failed to update session {thread_id} - no data returned")
                return False
                
        except Exception as e:
            print(f"❌ DB: Failed to update session {thread_id}: {e}")
            logger.error(f"Failed to update session {thread_id}: {e}")
            return False
    
    async def end_conversation_session(self, thread_id: str, summary: str = None) -> bool:
        """Mark conversation session as ended with optional summary"""
        print(f"🏁 DB: end_conversation_session called for {thread_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for session end")
            return False
        
        try:
            # Get session start time to calculate duration
            session_result = self.supabase.table('conversation_sessions')\
                .select('started_at')\
                .eq('thread_id', thread_id)\
                .execute()
            
            update_data = {
                'ended_at': datetime.utcnow().isoformat(),
                'last_activity': datetime.utcnow().isoformat()
            }
            
            if summary:
                update_data['conversation_summary'] = summary
            
            # Calculate session duration if we have start time
            if session_result.data and len(session_result.data) > 0:
                started_at = session_result.data[0].get('started_at')
                if started_at:
                    start_time = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
                    duration = (datetime.utcnow() - start_time.replace(tzinfo=None)).total_seconds()
                    update_data['session_duration_seconds'] = int(duration)
            
            result = self.supabase.table('conversation_sessions')\
                .update(update_data)\
                .eq('thread_id', thread_id)\
                .execute()
            
            if result.data:
                print(f"✅ DB: Successfully ended session {thread_id}")
                return True
            else:
                print(f"❌ DB: Failed to end session {thread_id}")
                return False
                
        except Exception as e:
            print(f"❌ DB: Failed to end session {thread_id}: {e}")
            logger.error(f"Failed to end session {thread_id}: {e}")
            return False

    # ============================================
    # CROSS-SESSION FUNCTIONS (PRESERVED)
    # ============================================
    
    async def get_user_interaction_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's recent interaction history across all sessions (PRESERVED)"""
        print(f"🔍 DB: get_user_interaction_history called for user {user_id}")
        
        if not self.supabase:
            print(f"❌ DB: No Supabase client for interaction history")
            return []
        
        try:
            result = self.supabase.table('interaction_logs')\
                .select('*')\
                .eq('user_id', user_id)\
                .order('timestamp', desc=True)\
                .limit(limit)\
                .execute()
            
            print(f"🔍 DB: Retrieved {len(result.data)} interactions")
            return result.data if result.data else []
            
        except Exception as e:
            print(f"❌ DB: Failed to get interaction history: {e}")
            return []

    async def get_user_search_patterns(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Analyze user's search patterns over time (PRESERVED)"""
        print(f"🔍 DB: get_user_search_patterns called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            
            # Get search-related interactions
            result = self.supabase.table('interaction_logs')\
                .select('intent, user_message, companies_returned, timestamp, confidence_score')\
                .eq('user_id', user_id)\
                .in_('intent', ['search_companies', 'refine_search', 'get_more_results'])\
                .gte('timestamp', cutoff_date)\
                .execute()
            
            interactions = result.data if result.data else []
            
            # Analyze patterns
            patterns = {
                "total_searches": len(interactions),
                "avg_companies_per_search": sum(i.get('companies_returned', 0) for i in interactions) / max(len(interactions), 1),
                "search_frequency": len(interactions) / max(days, 1),
                "avg_confidence": sum(i.get('confidence_score', 0) for i in interactions) / max(len(interactions), 1),
                "recent_searches": interactions[:10]
            }
            
            print(f"🔍 DB: Analyzed {len(interactions)} search interactions")
            return patterns
            
        except Exception as e:
            print(f"❌ DB: Failed to analyze search patterns: {e}")
            return {"error": str(e)}
    
    async def get_user_industry_patterns(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Analyze user's industry interest patterns (PRESERVED)"""
        print(f"🔍 DB: get_user_industry_patterns called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
            
            # Get interactions with messages
            result = self.supabase.table('interaction_logs')\
                .select('user_message, intent, timestamp')\
                .eq('user_id', user_id)\
                .gte('timestamp', cutoff_date)\
                .execute()
            
            interactions = result.data if result.data else []
            
            # Enhanced industry keyword analysis
            industry_mentions = {}
            industry_keywords = {
                'technology': ['tech', 'software', 'engineering', 'it', 'saas', 'platform', 'digital', 'startup', 'programming'],
                'finance': ['fintech', 'banking', 'finance', 'financial', 'payment', 'trading', 'investment', 'crypto', 'blockchain'],
                'healthcare': ['health', 'medical', 'biotech', 'pharma', 'clinical', 'therapeutics', 'hospital', 'patient'],
                'ai_ml': ['ai', 'artificial intelligence', 'machine learning', 'ml', 'deep learning', 'neural', 'data science'],
                'design': ['design', 'ux', 'ui', 'creative', 'graphic', 'visual', 'product design', 'user experience'],
                'marketing': ['marketing', 'digital marketing', 'advertising', 'growth', 'brand', 'content', 'social media'],
                'sales': ['sales', 'business development', 'account management', 'revenue', 'customer success'],
                'ecommerce': ['ecommerce', 'e-commerce', 'retail', 'marketplace', 'online shopping', 'shopify', 'amazon'],
                'gaming': ['gaming', 'game', 'esports', 'entertainment', 'mobile games', 'unity', 'unreal'],
                'renewable_energy': ['renewable', 'solar', 'wind', 'clean energy', 'sustainability', 'green tech', 'climate'],
                'biotech': ['biotech', 'biotechnology', 'life sciences', 'genomics', 'drug discovery', 'crispr'],
                'cybersecurity': ['cybersecurity', 'security', 'infosec', 'threat', 'privacy', 'penetration testing'],
                'blockchain': ['blockchain', 'crypto', 'cryptocurrency', 'web3', 'defi', 'nft', 'ethereum'],
                'education': ['education', 'edtech', 'learning', 'training', 'academic', 'university', 'school'],
                'transportation': ['transportation', 'logistics', 'mobility', 'automotive', 'shipping', 'uber', 'tesla'],
                'real_estate': ['real estate', 'property', 'construction', 'housing', 'commercial', 'proptech'],
                'food_beverage': ['food', 'beverage', 'restaurant', 'culinary', 'hospitality', 'delivery', 'agriculture'],
                'media': ['media', 'publishing', 'content', 'journalism', 'broadcast', 'streaming', 'netflix'],
                'aerospace': ['aerospace', 'aviation', 'space', 'defense', 'satellite', 'spacex', 'boeing'],
                'manufacturing': ['manufacturing', 'industrial', 'production', 'automation', 'factory', 'robotics'],
                'consulting': ['consulting', 'consultant', 'advisory', 'strategy', 'management consulting'],
                'music': ['music', 'audio', 'sound', 'recording', 'streaming', 'spotify', 'musician', 'band'],
                'fashion': ['fashion', 'clothing', 'apparel', 'luxury', 'textile', 'retail fashion'],
                'travel': ['travel', 'tourism', 'hospitality', 'airline', 'hotel', 'booking', 'airbnb'],
                'sports': ['sports', 'fitness', 'athletic', 'gym', 'wellness', 'health club', 'training'],
                'non_profit': ['non-profit', 'nonprofit', 'charity', 'foundation', 'social impact', 'ngo'],
                'government': ['government', 'public sector', 'municipal', 'federal', 'state', 'civil service'],
                'legal': ['legal', 'law', 'attorney', 'lawyer', 'paralegal', 'court', 'litigation'],
                'insurance': ['insurance', 'actuarial', 'risk management', 'claims', 'underwriting'],
                'telecommunications': ['telecom', 'telecommunications', 'wireless', 'network', 'internet provider']
            }
            
            for interaction in interactions:
                message = interaction.get('user_message', '')
                if message and isinstance(message, str):  # Fix: Handle null/None messages
                    message = message.lower()
                    for industry, keywords in industry_keywords.items():
                        if any(keyword in message for keyword in keywords):
                            industry_mentions[industry] = industry_mentions.get(industry, 0) + 1
            
            # Sort by frequency
            sorted_industries = sorted(industry_mentions.items(), key=lambda x: x[1], reverse=True)
            
            return {
                "industry_mentions": dict(sorted_industries),
                "primary_interest": sorted_industries[0][0] if sorted_industries else None,
                "interest_diversity": len(industry_mentions),
                "total_interactions": len(interactions)
            }
            
        except Exception as e:
            print(f"❌ DB: Failed to analyze industry patterns: {e}")
            return {"error": str(e)}
    
    async def get_user_engagement_metrics(self, user_id: str) -> Dict[str, Any]:
        """Get user engagement patterns and preferences (PRESERVED)"""
        print(f"🔍 DB: get_user_engagement_metrics called for user {user_id}")
        
        if not self.supabase:
            return {"error": "No database connection"}
        
        try:
            # Get conversation sessions
            sessions_result = self.supabase.table('conversation_sessions')\
                .select('*')\
                .eq('user_id', user_id)\
                .execute()
            
            sessions = sessions_result.data if sessions_result.data else []
            
            # Get interaction logs
            interactions_result = self.supabase.table('interaction_logs')\
                .select('*')\
                .eq('user_id', user_id)\
                .execute()
            
            interactions = interactions_result.data if interactions_result.data else []
            
            # Calculate metrics
            metrics = {
                "total_sessions": len(sessions),
                "total_interactions": len(interactions),
                "avg_session_length": sum(s.get('total_turns', 0) for s in sessions) / max(len(sessions), 1),
                "successful_searches": sum(1 for i in interactions if i.get('search_performed') and i.get('companies_returned', 0) > 0),
                "total_searches": sum(1 for i in interactions if i.get('search_performed')),
                "avg_response_time": sum(i.get('response_time_ms', 0) for i in interactions) / max(len(interactions), 1),
                "last_activity": max((s.get('last_activity') for s in sessions), default=None)
            }
            
            # Calculate success rates
            metrics["search_success_rate"] = metrics["successful_searches"] / max(metrics["total_searches"], 1)
            
            print(f"🔍 DB: Calculated engagement metrics for user {user_id}")
            return metrics
            
        except Exception as e:
            print(f"❌ DB: Failed to get engagement metrics: {e}")
            return {"error": str(e)}
    
    async def get_migration_status(self) -> Dict[str, Any]:
        """Get migration status from the database view (PRESERVED)"""
        print(f"🔍 DB: get_migration_status called")
        
        if not self.supabase:
            print(f"❌ DB: No database connection for migration status")
            return {"error": "No database connection"}
        
        try:
            result = self.supabase.table('migration_status').select('*').execute()
            
            print(f"🔍 DB: Migration status result: {result.data}")
            
            status = {}
            for row in result.data:
                status[row['table_name']] = {
                    'total_records': row['total_records'],
                    'records_with_user_id': row['records_with_user_id'],
                    'anonymous_records': row['anonymous_records']
                }
            
            print(f"✅ DB: Migration status: {status}")
            return status
            
        except Exception as e:
            print(f"❌ DB: Failed to get migration status: {e}")
            logger.error(f"Failed to get migration status: {e}")
            return {"error": str(e)}
    
    def is_available(self) -> bool:
        """Check if database operations are available (PRESERVED)"""
        available = self.supabase is not None
        print(f"🔍 DB: is_available() = {available}")
        return available

# Global instance (PRESERVED)
db_auth_manager = DatabaseAuthManager()

# ============================================
# CONVENIENCE FUNCTIONS (PRESERVED)
# ============================================

async def migrate_session_to_user(thread_id: str, user_id: str) -> bool:
    """Migrate anonymous session to authenticated user (PRESERVED)"""
    print(f"🔄 MAIN->DB: migrate_session_to_user({thread_id}, {user_id})")
    return await db_auth_manager.migrate_anonymous_session(thread_id, user_id)

async def create_user_session(thread_id: str, user_id: str) -> bool:
    """Create a new user session record (PRESERVED)"""
    print(f"📝 MAIN->DB: create_user_session({thread_id}, {user_id})")
    return await db_auth_manager.create_user_session(thread_id, user_id)

async def sync_profile_to_database(user_id: str, email: str, profile_data: Dict[str, Any]) -> bool:
    """
    ENHANCED: Sync profile data to user_profiles table with all 27+ fields
    FIXED: Proper field mapping to database schema
    """
    print(f"🔄 MAIN->DB: sync_profile_to_database({user_id}, {email}, {len(profile_data)} fields)")
    print(f"🔍 MAIN->DB: Fields: {list(profile_data.keys())}")
    return await db_auth_manager.upsert_user_profile(user_id, email, profile_data)

async def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user profile from database (PRESERVED)"""
    print(f"🔍 MAIN->DB: get_user_profile({user_id})")
    return await db_auth_manager.get_user_profile(user_id)

async def get_user_conversations(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Get user's recent conversations (PRESERVED)"""
    print(f"🔍 MAIN->DB: get_user_conversations({user_id}, {limit})")
    return await db_auth_manager.get_user_conversations(user_id, limit)

async def log_user_interaction(thread_id: str, user_id: Optional[str], interaction_data: Dict[str, Any]) -> bool:
    """Log a user interaction (PRESERVED)"""
    print(f"📝 MAIN->DB: log_user_interaction({thread_id}, {user_id})")
    full_data = {
        'thread_id': thread_id,
        'user_id': user_id,
        'timestamp': datetime.utcnow().isoformat(),
        'turn_number': 1,  # Default value for required field
        **interaction_data
    }
    return await db_auth_manager.create_interaction_log(full_data)


# Add this function to db_auth.py (around line 450, after the convenience functions)

def calculate_profile_completion(profile_data: Dict[str, Any]) -> float:
    """
    Calculate profile completion percentage based on 27 fields
    This ensures consistency with frontend calculation
    """
    # All 27 fields that count toward completion
    ALL_PROFILE_FIELDS = [
        # Essential (12)
        'current_role', 'current_company', 'target_industry', 'target_company',
        'work_preferences', 'target_company_type', 'target_role', 'career_goal',
        'years_experience', 'skills', 'education', 'location',
        
        # Soft Skills (4)
        'communication_style', 'teamwork_leadership', 'adaptability_creativity',
        'personality_type',
        
        # Extended (11)
        'name', 'project_experience', 'certifications', 'languages',
        'interests_hobbies', 'achievements', 'portfolio_links', 'published_works',
        'references', 'motivation_drivers', 'problem_solving_approach'
    ]
    
    filled_count = 0
    for field in ALL_PROFILE_FIELDS:
        value = profile_data.get(field)
        if value is not None and value != '':
            if isinstance(value, list):
                if len(value) > 0:
                    filled_count += 1
            else:
                filled_count += 1
    
    percentage = round((filled_count / len(ALL_PROFILE_FIELDS)) * 100, 1)
    
    print(f"📊 Profile completion: {filled_count}/{len(ALL_PROFILE_FIELDS)} = {percentage}%")
    
    return percentage

# ============================================
# CROSS-SESSION PERSONALIZATION FUNCTIONS (PRESERVED)
# ============================================

async def get_user_interaction_history(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get user's interaction history (PRESERVED)"""
    return await db_auth_manager.get_user_interaction_history(user_id, limit)

async def get_user_search_patterns(user_id: str, days: int = 30) -> Dict[str, Any]:
    """Get user's search patterns (PRESERVED)"""
    return await db_auth_manager.get_user_search_patterns(user_id, days)

async def get_user_industry_patterns(user_id: str, days: int = 30) -> Dict[str, Any]:
    """Get user's industry interest patterns (PRESERVED)"""
    return await db_auth_manager.get_user_industry_patterns(user_id, days)

async def get_user_engagement_metrics(user_id: str) -> Dict[str, Any]:
    """Get user engagement patterns (PRESERVED)"""
    return await db_auth_manager.get_user_engagement_metrics(user_id)

def is_database_available() -> bool:
    """Check if database operations are available (PRESERVED)"""
    return db_auth_manager.is_available()

# ============================================
# SESSION MANAGEMENT CONVENIENCE FUNCTIONS
# ============================================

async def update_conversation_session(thread_id: str, updates: Dict[str, Any]) -> bool:
    """Update conversation session with context data"""
    print(f"🔄 MAIN->DB: update_conversation_session({thread_id}, {list(updates.keys())})")
    return await db_auth_manager.update_conversation_session(thread_id, updates)

async def end_conversation_session(thread_id: str, summary: str = None) -> bool:
    """End conversation session with summary"""
    print(f"🏁 MAIN->DB: end_conversation_session({thread_id})")
    return await db_auth_manager.end_conversation_session(thread_id, summary)
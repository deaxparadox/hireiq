#!/usr/bin/env python3
"""
Simple Database Audit - Direct Table Analysis
Query tables directly to audit structure and security
"""

import os
import sys
from pathlib import Path
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime
import json

# Add backend to path
backend_dir = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_dir))

from config.settings import settings
from supabase import create_client, Client

class SimpleAuditor:
    def __init__(self):
        self.supabase: Optional[Client] = None
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "tables_found": {},
            "tables_missing": [],
            "rls_analysis": {},
            "conversation_sessions_analysis": {},
            "relationships": {},
            "security_recommendations": []
        }
    
    def connect_database(self):
        """Connect to Supabase database"""
        print("🔍 AUDIT: Connecting to Supabase database...")
        
        if not settings.supabase_url or not settings.backend_database_key:
            raise Exception("❌ Missing Supabase credentials")
        
        try:
            self.supabase = create_client(
                settings.supabase_url, 
                settings.backend_database_key
            )
            print(f"✅ Connected to database")
            return True
        except Exception as e:
            print(f"❌ Failed to connect: {e}")
            return False
    
    async def test_table_exists(self, table_name: str):
        """Test if table exists by querying it"""
        print(f"\n🔍 Testing table: {table_name}")
        
        try:
            # Try to query table with limit 1
            result = self.supabase.table(table_name).select('*').limit(1).execute()
            
            if result.data is not None:
                # Table exists, get sample data
                sample_data = result.data[0] if result.data else {}
                columns = list(sample_data.keys()) if sample_data else []
                
                # Try to get count
                count_result = self.supabase.table(table_name).select('*', count='exact').limit(1).execute()
                record_count = count_result.count if hasattr(count_result, 'count') else 'unknown'
                
                self.results["tables_found"][table_name] = {
                    "exists": True,
                    "columns": columns,
                    "sample_data": sample_data,
                    "record_count": record_count,
                    "has_user_id": "user_id" in columns,
                    "has_thread_id": "thread_id" in columns
                }
                
                print(f"   ✅ EXISTS - Columns: {columns}")
                print(f"   📊 Records: {record_count}")
                return True
            else:
                self.results["tables_missing"].append(table_name)
                print(f"   ❌ MISSING")
                return False
                
        except Exception as e:
            self.results["tables_missing"].append(table_name)
            print(f"   ❌ ERROR: {str(e)}")
            return False
    
    async def analyze_conversation_sessions(self):
        """Deep analysis of conversation_sessions table"""
        print(f"\n💬 DEEP ANALYSIS: conversation_sessions")
        print("=" * 50)
        
        if "conversation_sessions" not in self.results["tables_found"]:
            print("❌ conversation_sessions table does not exist")
            return
        
        table_info = self.results["tables_found"]["conversation_sessions"]
        current_columns = table_info["columns"]
        
        # ChatGPT-like requirements
        required_for_sidebar = {
            "conversation_title": "Display name for conversations",
            "first_message": "User's opening message", 
            "last_message_preview": "Preview of last exchange",
            "message_count": "Total messages in conversation",
            "has_companies": "Whether conversation found companies",
            "conversation_summary": "AI-generated summary",
            "is_pinned": "User can pin important conversations",
            "folder_id": "Organization into folders"
        }
        
        # Current essential fields
        current_essential = {
            "id": "✅" if "id" in current_columns else "❌",
            "thread_id": "✅" if "thread_id" in current_columns else "❌", 
            "user_id": "✅" if "user_id" in current_columns else "❌",
            "started_at": "✅" if "started_at" in current_columns else "❌",
            "last_activity": "✅" if "last_activity" in current_columns else "❌"
        }
        
        missing_fields = []
        for field in required_for_sidebar:
            if field not in current_columns:
                missing_fields.append(field)
        
        # Check if we have enough data to generate missing fields
        can_generate_title = "thread_id" in current_columns  # Can get from interaction_logs
        can_generate_count = "thread_id" in current_columns   # Can count from interaction_logs
        can_detect_companies = "thread_id" in current_columns # Can check search results
        
        self.results["conversation_sessions_analysis"] = {
            "current_columns": current_columns,
            "current_essential": current_essential,
            "required_for_sidebar": required_for_sidebar,
            "missing_fields": missing_fields,
            "can_generate_from_existing": {
                "conversation_title": can_generate_title,
                "message_count": can_generate_count,
                "has_companies": can_detect_companies,
                "first_message": can_generate_title,
                "last_message_preview": can_generate_title
            },
            "sidebar_ready": len(missing_fields) == 0
        }
        
        print(f"📋 Current columns ({len(current_columns)}): {current_columns}")
        print(f"✅ Essential fields: {[k for k,v in current_essential.items() if v == '✅']}")
        print(f"❌ Missing essential: {[k for k,v in current_essential.items() if v == '❌']}")
        print(f"📝 Missing for sidebar ({len(missing_fields)}): {missing_fields}")
        print(f"🔄 Can generate from existing data: {[k for k,v in self.results['conversation_sessions_analysis']['can_generate_from_existing'].items() if v]}")
    
    async def check_rls_with_test_query(self, table_name: str):
        """Check RLS by testing queries as different users"""
        print(f"\n🔒 RLS TEST: {table_name}")
        
        if table_name not in self.results["tables_found"]:
            return
        
        try:
            # Test query without user context (should fail if RLS is enabled)
            result = self.supabase.table(table_name).select('*').limit(1).execute()
            
            if result.data is not None:
                # Query succeeded - either no RLS or we have service role access
                print(f"   ⚠️  Query succeeded - RLS may not be enabled or using service role")
                
                # Check if table has user_id column
                has_user_id = self.results["tables_found"][table_name]["has_user_id"]
                
                self.results["rls_analysis"][table_name] = {
                    "query_succeeds": True,
                    "has_user_id": has_user_id,
                    "rls_recommendation": "Enable RLS" if has_user_id else "Not needed (no user data)"
                }
                
                if has_user_id:
                    self.results["security_recommendations"].append(
                        f"🚨 CRITICAL: Enable RLS on {table_name} (contains user data)"
                    )
                
            else:
                print(f"   ✅ Query blocked - RLS likely enabled")
                self.results["rls_analysis"][table_name] = {
                    "query_succeeds": False,
                    "rls_likely_enabled": True
                }
                
        except Exception as e:
            print(f"   ✅ Query failed: {str(e)} - RLS likely enabled")
            self.results["rls_analysis"][table_name] = {
                "query_succeeds": False,
                "error": str(e),
                "rls_likely_enabled": True
            }
    
    async def analyze_table_relationships(self):
        """Analyze relationships between tables"""
        print(f"\n🔗 TABLE RELATIONSHIPS ANALYSIS")
        print("=" * 50)
        
        user_id_tables = []
        thread_id_tables = []
        
        for table_name, table_info in self.results["tables_found"].items():
            if table_info["has_user_id"]:
                user_id_tables.append(table_name)
            if table_info["has_thread_id"]: 
                thread_id_tables.append(table_name)
        
        # Analyze data flow for conversation history
        conversation_data_sources = {}
        
        if "interaction_logs" in self.results["tables_found"]:
            conversation_data_sources["message_history"] = "interaction_logs"
            conversation_data_sources["conversation_title_source"] = "interaction_logs.user_message (first)"
            conversation_data_sources["message_count_source"] = "COUNT(interaction_logs)"
        
        if "user_profiles" in self.results["tables_found"]:
            conversation_data_sources["user_context"] = "user_profiles"
        
        if "saved_companies" in self.results["tables_found"]:
            conversation_data_sources["company_activity"] = "saved_companies"
        
        self.results["relationships"] = {
            "user_id_tables": user_id_tables,
            "thread_id_tables": thread_id_tables,
            "conversation_data_sources": conversation_data_sources
        }
        
        print(f"👤 Tables with user_id ({len(user_id_tables)}): {user_id_tables}")
        print(f"💬 Tables with thread_id ({len(thread_id_tables)}): {thread_id_tables}")
        print(f"🔄 Data sources for conversations: {list(conversation_data_sources.keys())}")

async def main():
    """Run simplified database audit"""
    print("🔍 SIMPLIFIED DATABASE AUDIT")
    print("=" * 60)
    print(f"Timestamp: {datetime.now()}")
    print(f"Purpose: Security & Conversation History Assessment")
    
    auditor = SimpleAuditor()
    
    if not auditor.connect_database():
        return
    
    # Test known tables from codebase
    known_tables = [
        'companies', 'conversation_sessions', 'interaction_logs', 
        'user_profiles', 'user_feedback', 'user_bookmarks', 
        'user_reports', 'saved_companies', 'user_behavior_summary', 
        'user_industry_patterns'
    ]
    
    print(f"\n📋 TESTING {len(known_tables)} KNOWN TABLES")
    print("=" * 50)
    
    for table_name in known_tables:
        await auditor.test_table_exists(table_name)
    
    # Analyze conversation requirements
    await auditor.analyze_conversation_sessions()
    
    # Check RLS status
    print(f"\n🔒 RLS SECURITY ANALYSIS")
    print("=" * 50)
    for table_name in auditor.results["tables_found"]:
        await auditor.check_rls_with_test_query(table_name)
    
    # Analyze relationships
    await auditor.analyze_table_relationships()
    
    # Save results
    with open('simple_audit_report.json', 'w') as f:
        json.dump(auditor.results, f, indent=2, default=str)
    
    # Print summary
    print(f"\n📊 AUDIT SUMMARY")
    print("=" * 50)
    print(f"Tables found: {len(auditor.results['tables_found'])}")
    print(f"Tables missing: {len(auditor.results['tables_missing'])}")
    print(f"Security issues: {len(auditor.results['security_recommendations'])}")
    
    print(f"\n✅ Tables that exist:")
    for table in auditor.results["tables_found"]:
        columns = len(auditor.results["tables_found"][table]["columns"])
        user_data = "👤" if auditor.results["tables_found"][table]["has_user_id"] else "🌐"
        print(f"   {user_data} {table} ({columns} columns)")
    
    print(f"\n❌ Tables that are missing:")
    for table in auditor.results["tables_missing"]:
        print(f"   - {table}")
    
    print(f"\n🚨 Security recommendations:")
    for rec in auditor.results["security_recommendations"]:
        print(f"   {rec}")
    
    # Conversation readiness
    conv_analysis = auditor.results.get("conversation_sessions_analysis", {})
    missing_count = len(conv_analysis.get("missing_fields", []))
    ready = missing_count == 0
    
    print(f"\n💬 Conversation History Status:")
    print(f"   Ready for ChatGPT-like sidebar: {'✅ Yes' if ready else f'❌ No ({missing_count} fields missing)'}")
    
    print(f"\n📄 Full report saved to: simple_audit_report.json")

if __name__ == "__main__":
    asyncio.run(main())
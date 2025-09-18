#!/usr/bin/env python3
"""
Database Security & Architecture Audit Script
Comprehensive analysis of Supabase database for conversation history implementation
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

class DatabaseAuditor:
    def __init__(self):
        self.supabase: Optional[Client] = None
        self.audit_results = {
            "timestamp": datetime.now().isoformat(),
            "tables": {},
            "rls_policies": {},
            "relationships": {},
            "conversation_analysis": {},
            "security_issues": [],
            "recommendations": []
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
            print(f"✅ Connected to database: {settings.supabase_url[:50]}...")
            return True
        except Exception as e:
            print(f"❌ Failed to connect: {e}")
            return False
    
    async def audit_all_tables(self):
        """Get complete inventory of all tables"""
        print("\n📊 AUDIT PHASE 1: Table Inventory")
        print("=" * 50)
        
        try:
            # Query information_schema for all tables
            result = self.supabase.rpc('get_table_schemas').execute()
            
            if not result.data:
                # Fallback: Get table list directly
                result = self.supabase.table('information_schema.tables')\
                    .select('table_name, table_schema')\
                    .eq('table_schema', 'public')\
                    .execute()
            
            print(f"📋 Found {len(result.data)} tables")
            
            for table_info in result.data:
                table_name = table_info.get('table_name')
                await self.analyze_table_structure(table_name)
                
        except Exception as e:
            print(f"⚠️  Fallback: Analyzing known tables due to: {e}")
            # Analyze known tables from codebase
            known_tables = [
                'companies', 'conversation_sessions', 'interaction_logs', 
                'user_profiles', 'user_feedback', 'user_bookmarks', 
                'user_reports', 'saved_companies', 'user_behavior_summary', 
                'user_industry_patterns'
            ]
            
            for table_name in known_tables:
                await self.analyze_table_structure(table_name)
    
    async def analyze_table_structure(self, table_name: str):
        """Analyze structure of a specific table"""
        print(f"\n🔍 Analyzing table: {table_name}")
        
        try:
            # Get table schema
            schema_result = self.supabase.rpc('get_table_columns', {
                'table_name_param': table_name
            }).execute()
            
            if not schema_result.data:
                # Fallback: Try direct query to see if table exists
                test_result = self.supabase.table(table_name).select('*').limit(1).execute()
                
                if test_result.data is not None:
                    # Table exists, get sample data to infer structure
                    sample = test_result.data[0] if test_result.data else {}
                    columns = list(sample.keys()) if sample else []
                    
                    self.audit_results["tables"][table_name] = {
                        "exists": True,
                        "columns": columns,
                        "sample_data": bool(test_result.data),
                        "record_count": len(test_result.data),
                        "inferred_structure": True
                    }
                    print(f"   ✅ Table exists with columns: {columns}")
                else:
                    self.audit_results["tables"][table_name] = {
                        "exists": False,
                        "error": "Table not found"
                    }
                    print(f"   ❌ Table does not exist")
            else:
                # Got schema information
                self.audit_results["tables"][table_name] = {
                    "exists": True,
                    "schema": schema_result.data,
                    "inferred_structure": False
                }
                print(f"   ✅ Schema retrieved: {len(schema_result.data)} columns")
                
        except Exception as e:
            print(f"   ❌ Error analyzing {table_name}: {str(e)}")
            self.audit_results["tables"][table_name] = {
                "exists": False,
                "error": str(e)
            }
    
    async def audit_rls_policies(self):
        """Audit Row Level Security policies for all tables"""
        print("\n🔒 AUDIT PHASE 2: RLS Security Policies")
        print("=" * 50)
        
        for table_name in self.audit_results["tables"]:
            if not self.audit_results["tables"][table_name].get("exists"):
                continue
                
            print(f"\n🔍 Checking RLS for: {table_name}")
            
            try:
                # Check if RLS is enabled
                rls_result = self.supabase.rpc('check_rls_status', {
                    'table_name_param': table_name
                }).execute()
                
                if not rls_result.data:
                    # Fallback: Query pg_tables
                    rls_result = self.supabase.rpc('sql', {
                        'query': f"""
                        SELECT relname, relrowsecurity 
                        FROM pg_class 
                        WHERE relname = '{table_name}' AND relkind = 'r'
                        """
                    }).execute()
                
                # Get policies
                policies_result = self.supabase.rpc('get_table_policies', {
                    'table_name_param': table_name
                }).execute()
                
                self.audit_results["rls_policies"][table_name] = {
                    "rls_enabled": bool(rls_result.data),
                    "policies": policies_result.data or [],
                    "policy_count": len(policies_result.data or [])
                }
                
                if rls_result.data and policies_result.data:
                    print(f"   ✅ RLS enabled with {len(policies_result.data)} policies")
                elif rls_result.data:
                    print(f"   ⚠️  RLS enabled but no policies found")
                    self.audit_results["security_issues"].append(
                        f"Table {table_name} has RLS enabled but no policies"
                    )
                else:
                    print(f"   ❌ RLS not enabled")
                    self.audit_results["security_issues"].append(
                        f"Table {table_name} has no RLS protection"
                    )
                    
            except Exception as e:
                print(f"   ❌ Error checking RLS: {str(e)}")
                self.audit_results["rls_policies"][table_name] = {
                    "error": str(e)
                }
    
    async def analyze_table_relationships(self):
        """Map relationships between tables"""
        print("\n🔗 AUDIT PHASE 3: Table Relationships")
        print("=" * 50)
        
        # Analyze user_id dependencies
        user_id_tables = []
        thread_id_tables = []
        
        for table_name, table_info in self.audit_results["tables"].items():
            if not table_info.get("exists"):
                continue
                
            columns = table_info.get("columns", [])
            
            if "user_id" in columns:
                user_id_tables.append(table_name)
                print(f"👤 {table_name} - linked by user_id")
            
            if "thread_id" in columns:
                thread_id_tables.append(table_name)
                print(f"💬 {table_name} - linked by thread_id")
        
        self.audit_results["relationships"] = {
            "user_id_tables": user_id_tables,
            "thread_id_tables": thread_id_tables,
            "conversation_data_flow": {
                "session_metadata": "conversation_sessions",
                "message_history": "interaction_logs", 
                "user_profile": "user_profiles",
                "user_behavior": "user_behavior_summary",
                "industry_patterns": "user_industry_patterns",
                "saved_companies": "saved_companies",
                "feedback": "user_feedback"
            }
        }
        
        print(f"\n📊 Data Flow Summary:")
        print(f"   - {len(user_id_tables)} tables linked by user_id")
        print(f"   - {len(thread_id_tables)} tables linked by thread_id")
    
    async def analyze_conversation_requirements(self):
        """Analyze conversation_sessions vs ChatGPT requirements"""
        print("\n💬 AUDIT PHASE 4: Conversation History Analysis")
        print("=" * 50)
        
        if "conversation_sessions" not in self.audit_results["tables"]:
            print("❌ conversation_sessions table not found")
            return
        
        current_columns = self.audit_results["tables"]["conversation_sessions"].get("columns", [])
        
        # Required for ChatGPT-like sidebar
        required_fields = {
            "conversation_title": "Display name for sidebar",
            "first_message": "User's initial message", 
            "last_message_preview": "Preview of last exchange",
            "message_count": "Total messages in conversation",
            "has_companies": "Whether conversation found companies",
            "conversation_summary": "AI-generated summary",
            "is_pinned": "User can pin conversations",
            "folder_id": "Organization into folders"
        }
        
        # Current fields analysis
        current_fields = {
            "id": "Primary key" if "id" in current_columns else "❌ Missing",
            "thread_id": "Session identifier" if "thread_id" in current_columns else "❌ Missing",
            "user_id": "User authentication" if "user_id" in current_columns else "❌ Missing",
            "started_at": "Creation timestamp" if "started_at" in current_columns else "❌ Missing",
            "last_activity": "Last update time" if "last_activity" in current_columns else "❌ Missing",
        }
        
        missing_fields = []
        for field, description in required_fields.items():
            if field not in current_columns:
                missing_fields.append(field)
        
        self.audit_results["conversation_analysis"] = {
            "current_columns": current_columns,
            "current_fields": current_fields,
            "required_fields": required_fields,
            "missing_fields": missing_fields,
            "conversation_ready": len(missing_fields) == 0
        }
        
        print(f"📋 Current columns: {current_columns}")
        print(f"❌ Missing for ChatGPT-like functionality: {missing_fields}")
        
        if missing_fields:
            self.audit_results["recommendations"].append(
                f"Add conversation metadata fields: {', '.join(missing_fields)}"
            )
    
    async def generate_security_report(self):
        """Generate comprehensive security recommendations"""
        print("\n🛡️  AUDIT PHASE 5: Security Recommendations")
        print("=" * 50)
        
        # Check for tables without RLS
        unprotected_tables = []
        for table_name, rls_info in self.audit_results["rls_policies"].items():
            if not rls_info.get("rls_enabled") and not rls_info.get("error"):
                unprotected_tables.append(table_name)
        
        if unprotected_tables:
            self.audit_results["recommendations"].append(
                f"🚨 CRITICAL: Enable RLS on tables: {', '.join(unprotected_tables)}"
            )
        
        # Check for missing user isolation
        user_tables = self.audit_results["relationships"]["user_id_tables"]
        for table in user_tables:
            rls_info = self.audit_results["rls_policies"].get(table, {})
            if not rls_info.get("rls_enabled"):
                self.audit_results["recommendations"].append(
                    f"🔒 Add user isolation policy for {table}"
                )
        
        print(f"🚨 Security Issues Found: {len(self.audit_results['security_issues'])}")
        for issue in self.audit_results["security_issues"]:
            print(f"   - {issue}")
        
        print(f"\n💡 Recommendations: {len(self.audit_results['recommendations'])}")
        for rec in self.audit_results["recommendations"]:
            print(f"   - {rec}")
    
    async def save_audit_report(self):
        """Save comprehensive audit report"""
        report_file = "database_audit_report.json"
        
        with open(report_file, 'w') as f:
            json.dump(self.audit_results, f, indent=2, default=str)
        
        print(f"\n📄 Audit report saved to: {report_file}")
        
        # Print summary
        print(f"\n📊 AUDIT SUMMARY")
        print("=" * 50)
        print(f"Tables analyzed: {len(self.audit_results['tables'])}")
        print(f"Tables existing: {sum(1 for t in self.audit_results['tables'].values() if t.get('exists'))}")
        print(f"Security issues: {len(self.audit_results['security_issues'])}")
        print(f"Recommendations: {len(self.audit_results['recommendations'])}")
        
        # Conversation readiness
        conv_ready = self.audit_results["conversation_analysis"].get("conversation_ready", False)
        missing_count = len(self.audit_results["conversation_analysis"].get("missing_fields", []))
        print(f"Conversation history ready: {'✅ Yes' if conv_ready else f'❌ No ({missing_count} fields missing)'}")

async def main():
    """Run complete database audit"""
    print("🔍 DATABASE SECURITY & ARCHITECTURE AUDIT")
    print("=" * 60)
    print(f"Timestamp: {datetime.now()}")
    print(f"Target: Supabase Database")
    print(f"Purpose: Conversation History Implementation & Security Review")
    
    auditor = DatabaseAuditor()
    
    # Connect to database
    if not auditor.connect_database():
        return
    
    try:
        # Run all audit phases
        await auditor.audit_all_tables()
        await auditor.audit_rls_policies()
        await auditor.analyze_table_relationships()
        await auditor.analyze_conversation_requirements()
        await auditor.generate_security_report()
        await auditor.save_audit_report()
        
        print(f"\n✅ Audit completed successfully")
        
    except Exception as e:
        print(f"\n❌ Audit failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
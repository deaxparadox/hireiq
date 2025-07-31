# Create: backend/test_state_persistence.py
"""
Test script to inspect database state and verify persistence
"""

import asyncio
import sqlite3
import json
from pathlib import Path

async def inspect_database():
    """Inspect the SQLite database to see stored conversations"""
    
    db_path = Path("career_advisor.db")
    if not db_path.exists():
        print("❌ Database file not found!")
        return
    
    print("🔍 INSPECTING CONVERSATION DATABASE")
    print("=" * 50)
    
    # Connect to database
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    try:
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print(f"📊 Tables found: {[table[0] for table in tables]}")
        
        # Inspect checkpoints table (where conversation state is stored)
        for table_name in [table[0] for table in tables]:
            print(f"\n📋 TABLE: {table_name}")
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
            rows = cursor.fetchall()
            
            if rows:
                # Get column names
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = [col[1] for col in cursor.fetchall()]
                print(f"   Columns: {columns}")
                
                for i, row in enumerate(rows):
                    print(f"   Row {i+1}: {row[:3]}...")  # Show first 3 fields
                    
                    # If this looks like checkpoint data, try to decode it
                    if 'checkpoint' in table_name.lower() and len(row) > 2:
                        try:
                            # Try to decode the state (usually in column 2 or 3)
                            for col_idx in range(len(row)):
                                if isinstance(row[col_idx], (str, bytes)) and len(str(row[col_idx])) > 100:
                                    try:
                                        if isinstance(row[col_idx], bytes):
                                            decoded = json.loads(row[col_idx].decode())
                                        else:
                                            decoded = json.loads(row[col_idx])
                                        
                                        print(f"   📦 DECODED STATE from column {col_idx}:")
                                        print(f"      Thread ID: {decoded.get('configurable', {}).get('thread_id', 'N/A')}")
                                        
                                        values = decoded.get('values', {})
                                        if values:
                                            print(f"      Profile fields: {len(values.get('profile', {}))}")
                                            print(f"      Messages: {len(values.get('messages', []))}")
                                            print(f"      Context keys: {list(values.get('conversation_context', {}).keys())}")
                                            
                                            # Show current search if available
                                            current_search = values.get('conversation_context', {}).get('current_search')
                                            if current_search:
                                                print(f"      🔍 Current Search: {current_search}")
                                        break
                                    except:
                                        continue
                        except Exception as e:
                            continue
            else:
                print(f"   (Empty table)")
                
    except Exception as e:
        print(f"❌ Error inspecting database: {e}")
    
    finally:
        conn.close()

if __name__ == "__main__":
    asyncio.run(inspect_database())
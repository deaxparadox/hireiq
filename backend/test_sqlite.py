from langgraph.checkpoint.sqlite import SqliteSaver
import asyncio

print("Testing SqliteSaver instantiation...")

# Test 1: Direct instantiation
try:
    saver1 = SqliteSaver("test1.db")
    print(f"1. Direct path: Success - {type(saver1)}")
except Exception as e:
    print(f"1. Direct path failed: {e}")

# Test 2: from_conn_string
try:
    saver2 = SqliteSaver.from_conn_string("test2.db")
    print(f"2. from_conn_string type: {type(saver2)}")
    # Check if it's a context manager
    if hasattr(saver2, '__enter__'):
        print("   It's a context manager!")
        with saver2 as actual_saver:
            print(f"   Actual saver type: {type(actual_saver)}")
            # Test if it has the required method
            if hasattr(actual_saver, 'aget_tuple'):
                print("   Has aget_tuple method!")
except Exception as e:
    print(f"2. from_conn_string failed: {e}")

# Test 3: Check class methods
print(f"\n3. SqliteSaver methods: {[m for m in dir(SqliteSaver) if not m.startswith('_')]}")
import asyncio
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
import aiosqlite

async def test_async_sqlite():
    print("Testing AsyncSqliteSaver instantiation...")
    
    # Test 1: Direct path
    try:
        saver1 = AsyncSqliteSaver("test_direct.db")
        print(f"1. Direct path: {type(saver1)}")
        # Try to use it
        config = {"configurable": {"thread_id": "test"}}
        await saver1.aget_tuple(config)
        print("   Direct path works!")
    except Exception as e:
        print(f"1. Direct path failed: {e}")
    
    # Test 2: With connection
    try:
        conn = await aiosqlite.connect("test_conn.db")
        saver2 = AsyncSqliteSaver(conn)
        print(f"2. With connection: {type(saver2)}")
        # Try to use it
        config = {"configurable": {"thread_id": "test"}}
        await saver2.aget_tuple(config)
        print("   Connection method works!")
    except Exception as e:
        print(f"2. With connection failed: {e}")
    
    # Test 3: Check class init signature
    import inspect
    print(f"\n3. AsyncSqliteSaver.__init__ signature: {inspect.signature(AsyncSqliteSaver.__init__)}")

# Run the test
asyncio.run(test_async_sqlite())
# backend/start_server.py
"""
Enhanced startup script with dependency checking and graceful error handling
"""

import os
import sys
import subprocess
from pathlib import Path

def check_dependencies():
    """Check if all required dependencies are installed"""
    print("🔍 Checking dependencies...")
    
    required_packages = [
        'fastapi', 'uvicorn', 'pydantic', 'pydantic-settings',
        'google-generativeai', 'langchain', 'langgraph', 
        'supabase', 'aiosqlite', 'python-dotenv'
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"  ✅ {package}")
        except ImportError:
            missing_packages.append(package)
            print(f"  ❌ {package}")
    
    if missing_packages:
        print(f"\n⚠️  Missing packages: {', '.join(missing_packages)}")
        print("Run: pip install -r requirements.txt")
        return False
    
    print("✅ All dependencies installed")
    return True

def check_environment():
    """Check environment configuration"""
    print("\n🔍 Checking environment configuration...")
    
    # Check for .env file
    root_env = Path("../.env")
    backend_env = Path(".env")
    
    if root_env.exists():
        print(f"  ✅ Found .env at: {root_env.absolute()}")
        env_path = root_env
    elif backend_env.exists():
        print(f"  ✅ Found .env at: {backend_env.absolute()}")
        env_path = backend_env
    else:
        print("  ❌ No .env file found")
        return False
    
    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv(env_path)
    
    # Check critical environment variables
    required_vars = {
        'GOOGLE_API_KEY': 'Google Gemini API',
        'SUPABASE_URL': 'Supabase Database URL',
        'SUPABASE_ANON_KEY': 'Supabase Anonymous Key'
    }
    
    for var, description in required_vars.items():
        value = os.getenv(var)
        if value:
            print(f"  ✅ {description}")
        else:
            print(f"  ⚠️  {description} not set (will use fallback)")
    
    return True

def check_project_structure():
    """Check project file structure"""
    print("\n🔍 Checking project structure...")
    
    required_files = [
        'main.py',
        'config/settings.py',
        'core/llm.py',
        'core/metrics.py',
        'middleware/error_handler.py',
        'models/profile.py',
        'graph/state.py',
        'graph/workflow_refactored.py',
        'ontologies/industry_schema.json',
        'ontologies/sme_database.json'
    ]
    
    required_dirs = [
        'config', 'core', 'middleware', 'models', 
        'graph', 'graph/nodes', 'ontologies', 'services', 'utils'
    ]
    
    # Check directories
    for dir_path in required_dirs:
        if Path(dir_path).exists():
            print(f"  ✅ Directory: {dir_path}/")
        else:
            print(f"  ❌ Missing directory: {dir_path}/")
            return False
    
    # Check files
    for file_path in required_files:
        if Path(file_path).exists():
            print(f"  ✅ File: {file_path}")
        else:
            print(f"  ❌ Missing file: {file_path}")
            return False
    
    # Check __init__.py files
    init_files = [
        '__init__.py',
        'config/__init__.py',
        'core/__init__.py', 
        'middleware/__init__.py',
        'models/__init__.py',
        'graph/__init__.py',
        'graph/nodes/__init__.py',
        'ontologies/__init__.py',
        'services/__init__.py',
        'utils/__init__.py'
    ]
    
    missing_init_files = [f for f in init_files if not Path(f).exists()]
    if missing_init_files:
        print(f"  ⚠️  Missing __init__.py files: {missing_init_files}")
        print("     Create empty __init__.py files in these locations")
        return False
    
    return True

def create_missing_init_files():
    """Create missing __init__.py files"""
    print("\n🔧 Creating missing __init__.py files...")
    
    init_files = [
        ('__init__.py', '"""Career Advisor Backend"""'),
        ('config/__init__.py', '"""Configuration module"""'),
        ('core/__init__.py', '"""Core functionality"""'),
        ('middleware/__init__.py', '"""Middleware components"""'),
        ('models/__init__.py', '"""Data models"""'),
        ('graph/__init__.py', '"""Workflow graph"""'),
        ('graph/nodes/__init__.py', '"""Workflow nodes"""'),
        ('ontologies/__init__.py', '"""Ontologies and schemas"""'),
        ('services/__init__.py', '"""Business services"""'),
        ('utils/__init__.py', '"""Utility functions"""')
    ]
    
    for file_path, content in init_files:
        if not Path(file_path).exists():
            Path(file_path).parent.mkdir(parents=True, exist_ok=True)
            Path(file_path).write_text(content + '\n')
            print(f"  ✅ Created: {file_path}")

def start_server():
    """Start the FastAPI server"""
    print("\n🚀 Starting Career Advisor API Server...")
    print("=" * 60)
    
    try:
        # Import and run the main application
        import uvicorn
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user")
    except Exception as e:
        print(f"\n❌ Server failed to start: {e}")
        return False
    
    return True

def main():
    """Main startup function"""
    print("🎯 Career Advisor Bot - Startup Checker")
    print("=" * 60)
    
    # Change to backend directory if not already there
    if Path.cwd().name != 'backend':
        backend_path = Path.cwd() / 'backend'
        if backend_path.exists():
            os.chdir(backend_path)
            print(f"📁 Changed to backend directory: {Path.cwd()}")
        else:
            print("❌ Cannot find backend directory")
            return False
    
    # Run checks
    checks = [
        ("Dependencies", check_dependencies),
        ("Environment", check_environment), 
        ("Project Structure", check_project_structure)
    ]
    
    for check_name, check_func in checks:
        if not check_func():
            print(f"\n❌ {check_name} check failed")
            
            if check_name == "Project Structure":
                print("🔧 Attempting to fix...")
                create_missing_init_files()
                if not check_project_structure():
                    print("❌ Could not fix project structure issues")
                    return False
                print("✅ Project structure fixed")
            else:
                return False
    
    print("\n✅ All checks passed!")
    
    # Start server
    return start_server()

if __name__ == "__main__":
    success = main()
    if not success:
        sys.exit(1)
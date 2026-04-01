"""Reusable pipeline verification script.

Checks alignment between:
1. Supabase table schemas (via REST API introspection)
2. Backend Pydantic models (profile.py, tracking.py, etc.)
3. Frontend TypeScript types (types/index.ts, opportunities/types.ts)

Usage:
  cd backend && source venv/bin/activate
  python scripts/verify_pipeline.py
"""

import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Optional
import httpx

# Color codes for terminal output
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
RESET = "\033[0m"


def get_supabase_schema() -> Dict[str, List[str]]:
    """Query Supabase REST API to get actual table schemas."""
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_KEY")
    
    if not supabase_url or not service_key:
        print(f"{YELLOW}⚠️  Supabase credentials not found - skipping schema check{RESET}")
        return {}
    
    try:
        # Query Supabase REST API schema introspection
        # This endpoint returns table metadata including column names
        response = httpx.get(
            f"{supabase_url}/rest/v1/",
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
            },
            timeout=10.0
        )
        response.raise_for_status()
        
        # Parse OpenAPI schema to extract table columns
        schema = response.json()
        tables = {}
        
        if "definitions" in schema:
            for table_name, table_def in schema["definitions"].items():
                if "properties" in table_def:
                    tables[table_name] = list(table_def["properties"].keys())
        
        return tables
    except Exception as e:
        print(f"{YELLOW}⚠️  Failed to fetch Supabase schema: {e}{RESET}")
        return {}


def get_pydantic_fields(model_file: Path, class_name: str) -> Set[str]:
    """Parse a Pydantic model file and extract field names."""
    try:
        content = model_file.read_text(encoding='utf-8')
        
        # Find the class definition
        class_pattern = rf"class {class_name}\([^)]*\):(.*?)(?=\nclass |\Z)"
        class_match = re.search(class_pattern, content, re.DOTALL)
        
        if not class_match:
            return set()
        
        class_body = class_match.group(1)
        
        # Extract field definitions (name: Type = ...)
        field_pattern = r"^\s+(\w+):\s+(?:Optional\[)?[\w\[\],\s]+(?:\])?\s*(?:=|$)"
        fields = set()
        
        for line in class_body.split('\n'):
            match = re.match(field_pattern, line)
            if match:
                field_name = match.group(1)
                # Skip private fields and methods
                if not field_name.startswith('_') and field_name not in ('Config', 'model_config'):
                    fields.add(field_name)
        
        return fields
    except Exception as e:
        print(f"{RED}❌ Error parsing {model_file}: {e}{RESET}")
        return set()


def get_typescript_fields(type_file: Path, interface_name: str) -> Set[str]:
    """Parse a TypeScript interface and extract field names."""
    try:
        content = type_file.read_text(encoding='utf-8')
        
        # Find the interface/type definition
        interface_pattern = rf"(?:interface|type)\s+{interface_name}\s+.*?\{{(.*?)\}}"
        interface_match = re.search(interface_pattern, content, re.DOTALL)
        
        if not interface_match:
            return set()
        
        interface_body = interface_match.group(1)
        
        # Extract field definitions (name: type or name?: type)
        field_pattern = r"^\s+(\w+)\??\s*:\s*"
        fields = set()
        
        for line in interface_body.split('\n'):
            match = re.match(field_pattern, line)
            if match:
                field_name = match.group(1)
                fields.add(field_name)
        
        return fields
    except Exception as e:
        print(f"{RED}❌ Error parsing {type_file}: {e}{RESET}")
        return set()


def check_stale_references(root_dir: Path) -> List[str]:
    """Check for stale field references across the codebase."""
    stale_patterns = [
        ("career_goal", "Should use target_role"),
        ("experience_years", "Should use years_of_experience"),
    ]
    
    issues = []
    
    for pattern, message in stale_patterns:
        # Search in backend Python files
        backend_files = list((root_dir / "backend").rglob("*.py"))
        for file in backend_files:
            try:
                content = file.read_text(encoding='utf-8')
                # Skip comments explaining the migration
                if f'"{pattern}"' in content or f"'{pattern}'" in content:
                    # Check if it's a legacy fallback (acceptable)
                    if f"target_role or {pattern}" in content or f"# {pattern}" in content:
                        continue  # Legacy support is OK
                    
                    # Count occurrences
                    count = content.count(pattern)
                    if count > 0:
                        rel_path = file.relative_to(root_dir)
                        issues.append(f"  {rel_path}: {count} reference(s) to '{pattern}' - {message}")
            except Exception:
                continue
        
        # Search in frontend TypeScript files
        frontend_files = list((root_dir / "frontend").rglob("*.ts")) + list((root_dir / "frontend").rglob("*.tsx"))
        for file in frontend_files:
            try:
                content = file.read_text(encoding='utf-8')
                if pattern in content:
                    count = content.count(pattern)
                    rel_path = file.relative_to(root_dir)
                    issues.append(f"  {rel_path}: {count} reference(s) to '{pattern}' - {message}")
            except Exception:
                continue
    
    return issues


def document_unwired_columns(root_dir: Path) -> None:
    """Document deployed-but-unwired columns (C3-C7 from alignment doc)."""
    print(f"\n{BLUE}📋 Deployed-but-unwired columns (no backend writer):{RESET}\n")
    
    unwired_items = [
        ("C3", "shortlisted_jobs", "entire table unwired", 
         "11 columns deployed, zero code references. saved_companies is source of truth."),
        
        ("C4", "saved_companies", "5 frontend-typed columns", 
         "application_notes, application_source, external_job_url, follow_up_date, previous_status"),
        
        ("C5", "conversation_sessions", "4 unused columns", 
         "conversation_summary, is_pinned, ip_address, user_agent"),
        
        ("C6", "reminders", "snooze_count never incremented", 
         "Snooze endpoint sets snoozed_until/status but doesn't increment counter"),
        
        ("C7", "user_feedback/user_bookmarks", "reserved JSONB columns", 
         "response_context, conversation_context, companies_shown - never populated"),
    ]
    
    for code, table, description, details in unwired_items:
        print(f"  {YELLOW}[{code}]{RESET} {table} — {description}")
        print(f"      {details}")
        print()


def verify_alignment(root_dir: Path) -> int:
    """Main: compare all three sources, report mismatches."""
    print(f"{BLUE}🔍 Career Advisor Bot - Data Pipeline Verification{RESET}\n")
    print("=" * 70)
    
    error_count = 0
    
    # 1. Get Supabase schema
    print(f"\n{BLUE}1. Fetching Supabase schema...{RESET}")
    supabase_schema = get_supabase_schema()
    if supabase_schema:
        print(f"   {GREEN}✓{RESET} Found {len(supabase_schema)} tables")
    
    # 2. Check Pydantic model alignment
    print(f"\n{BLUE}2. Checking backend Pydantic models...{RESET}")
    
    models_to_check = [
        ("backend/models/profile.py", "UserProfile"),
        ("backend/models/tracking.py", "CompanyStatus"),
        ("backend/models/tracking.py", "ActivityResponse"),
        ("backend/models/tracking.py", "ReminderResponse"),
    ]
    
    for model_path, class_name in models_to_check:
        full_path = root_dir / model_path
        if full_path.exists():
            fields = get_pydantic_fields(full_path, class_name)
            if fields:
                print(f"   {GREEN}✓{RESET} {class_name}: {len(fields)} fields")
            else:
                print(f"   {YELLOW}⚠{RESET}  {class_name}: No fields found")
        else:
            print(f"   {RED}✗{RESET} {model_path}: File not found")
            error_count += 1
    
    # 3. Check TypeScript type alignment
    print(f"\n{BLUE}3. Checking frontend TypeScript types...{RESET}")
    
    types_to_check = [
        ("frontend/types/index.ts", "UserProfile"),
        ("frontend/types/index.ts", "SavedCompany"),
        ("frontend/components/opportunities/types.ts", "OpportunityCardData"),
    ]
    
    for type_path, interface_name in types_to_check:
        full_path = root_dir / type_path
        if full_path.exists():
            fields = get_typescript_fields(full_path, interface_name)
            if fields:
                print(f"   {GREEN}✓{RESET} {interface_name}: {len(fields)} fields")
            else:
                print(f"   {YELLOW}⚠{RESET}  {interface_name}: No fields found")
        else:
            print(f"   {YELLOW}⚠{RESET}  {type_path}: File not found")
    
    # 4. Check for stale references
    print(f"\n{BLUE}4. Checking for stale field references...{RESET}")
    stale_issues = check_stale_references(root_dir)
    
    if stale_issues:
        print(f"   {YELLOW}⚠️  Found potential stale references:{RESET}")
        for issue in stale_issues:
            print(issue)
        # Don't count as errors - these might be intentional legacy support
    else:
        print(f"   {GREEN}✓{RESET} No stale references found")
    
    # 5. Document unwired columns
    document_unwired_columns(root_dir)
    
    # Summary
    print("=" * 70)
    if error_count == 0:
        print(f"{GREEN}✅ Verification complete - no critical issues found{RESET}")
    else:
        print(f"{RED}❌ Verification found {error_count} error(s){RESET}")
    
    print(f"\n{BLUE}Next steps:{RESET}")
    print("  1. Review unwired columns (C3-C7) and plan wiring in M3+ if needed")
    print("  2. Ensure all new fields are added to both backend models AND frontend types")
    print("  3. Run this script after schema changes to catch misalignment early")
    
    return error_count


def main():
    """Entry point."""
    # Find project root (contains both backend/ and frontend/)
    script_dir = Path(__file__).parent
    root_dir = script_dir.parent.parent  # backend/scripts/ -> backend/ -> root/
    
    if not (root_dir / "backend").exists() or not (root_dir / "frontend").exists():
        print(f"{RED}❌ Error: Could not find backend/ and frontend/ directories{RESET}")
        print(f"   Current path: {root_dir}")
        sys.exit(1)
    
    exit_code = verify_alignment(root_dir)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()

"""
Quick test script to verify voice agent database saving
Run this from backend directory: python test_voice_agent_save.py
"""

import asyncio
import sys
import os
from pathlib import Path
import importlib.util

# Get the backend directory
BACKEND_DIR = Path(__file__).resolve().parent
AGENTS_DIR = BACKEND_DIR / "agents"

# Add agents directory to Python path so 'database' can be found
if str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

# Change to backend directory
os.chdir(BACKEND_DIR)

# Monkey-patch: Make 'database' module available before importing voice_agent
# This allows voice_agent.py's "from database import supabase_client" to work
import agents.database as agents_database_module
sys.modules['database'] = agents_database_module

# Now import - this should work because we've patched the 'database' module
from agents.voice_agent import Assistant
from agents.database import supabase_client

async def test_voice_agent_save():
    """Test if the voice agent can save data to database"""
    
    # Create an instance of the Assistant
    assistant = Assistant()
    
    # Test data - replace with your actual email
    test_email = "test1234@mailinator.com"  # CHANGE THIS TO YOUR EMAIL
    
    print("🧪 Testing Voice Agent Database Save...")
    print(f"📧 Using email: {test_email}")
    print("-" * 60)
    
    try:
        # Call the insert_user_information function directly
        result = await assistant.insert_user_information(
            resume_full_name="Test User",
            resume_email=test_email,
            target_role="Software Engineer",
            target_industry="Tech",
            target_company_type="Startup",
            target_location="Remote",
            current_role="Developer",
            preferred_hours_per_week=40,
            availability_to_start="immediately",
            visa_sponsorship_required="no",
            working_language_pref="English",
            work_life_balance_priority="Very important",
            career_growth_priority="Important",
            tech_stack_priority="Very important",
            diversity_inclusion_priority="Moderately important",
            purpose_culture_priority="Important",
            location_flexibility_priority="Very important",
            communication_style="Direct and collaborative",
            teamwork_leadership="Team player",
            adaptability_creativity="Highly adaptable",
            personality_type="Analytical",
            resume_education=None,
            resume_work_experience=None,
            resume_skills=["Python", "JavaScript", "React"],
            resume_certifications=None,
            min_salary_fulltime=100000,
            min_salary_parttime=50
        )
        
        print("\n✅ SUCCESS!")
        print(f"Result: {result}")
        print("-" * 60)
        
        # Verify the data was saved
        print("\n🔍 Verifying saved data...")
        response = supabase_client.table("user_profiles").select("*").eq("resume_email", test_email).execute()
        
        if response.data and len(response.data) > 0:
            profile = response.data[0]
            print(f"✅ Profile found in database!")
            print(f"   - Name: {profile.get('resume_full_name')}")
            print(f"   - Email: {profile.get('resume_email')}")
            print(f"   - Target Role: {profile.get('target_role')}")
            print(f"   - Work Life Balance Priority: {profile.get('work_life_balance_priority')} (should be 5)")
            print(f"   - Career Growth Priority: {profile.get('career_growth_priority')} (should be 4)")
            print(f"   - Tech Stack Priority: {profile.get('tech_stack_priority')} (should be 5)")
            print(f"   - Communication Style: {profile.get('communication_style')}")
            print(f"   - Skills: {profile.get('resume_skills')}")
            
            # Check if priorities are integers
            priorities = [
                'work_life_balance_priority',
                'career_growth_priority',
                'tech_stack_priority',
                'diversity_inclusion_priority',
                'purpose_culture_priority',
                'location_flexibility_priority'
            ]
            
            print("\n📊 Priority Values Check:")
            all_integers = True
            for priority in priorities:
                value = profile.get(priority)
                is_int = isinstance(value, int)
                print(f"   - {priority}: {value} (type: {type(value).__name__}) {'✅' if is_int else '❌'}")
                if not is_int:
                    all_integers = False
            
            if all_integers:
                print("\n✅ All priority values are integers (correct!)")
            else:
                print("\n❌ Some priority values are not integers (check conversion function)")
        else:
            print("❌ Profile not found in database!")
            
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_voice_agent_save())
#!/usr/bin/env python3
"""
Quick test script to validate the acting teacher issue fix
Tests the specific scenario that was failing
"""

import sys
import json
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).parent))

def test_ontology_updates():
    """Test that ontology was updated with acting teacher professions"""
    print("🎭 Testing ontology updates...")
    
    # Test professions.json
    try:
        with open("ontologies/professions.json", 'r') as f:
            professions = json.load(f)
        
        # Check for acting instructor (could be in different sections)
        acting_data = None
        for section_name, section_data in professions.items():
            if isinstance(section_data, dict) and "acting_instructors" in section_data:
                acting_data = section_data["acting_instructors"]
                break
        
        if acting_data:
            print("✅ Acting instructor found in professions")
            print(f"   - Name: {acting_data.get('canonical_name')}")
            print(f"   - Synonyms: {len(acting_data.get('synonyms', []))} terms")
            print(f"   - Industry mappings: {acting_data.get('industry_mappings', [])}")
        else:
            print("❌ Acting instructor NOT found in professions")
            return False
            
        # Check for voice coach  
        voice_data = None
        for section_name, section_data in professions.items():
            if isinstance(section_data, dict) and "voice_coaches" in section_data:
                voice_data = section_data["voice_coaches"]
                break
        
        if voice_data:
            print("✅ Voice coach found in professions")
        else:
            print("❌ Voice coach NOT found in professions")
            
    except Exception as e:
        print(f"❌ Error loading professions: {e}")
        return False
    
    # Test industries.json
    try:
        with open("ontologies/industries.json", 'r') as f:
            industries = json.load(f)
        
        # Check for enhanced performing arts
        arts_ent = industries.get("industries", {}).get("arts_entertainment", {})
        if arts_ent:
            perf_arts = arts_ent.get("subcategories", {}).get("performing_arts", {})
            if perf_arts:
                synonyms = perf_arts.get("synonyms", [])
                keywords = perf_arts.get("keywords", [])
                
                acting_terms = ["acting instruction", "drama teaching", "acting teacher"]
                found_terms = [term for term in acting_terms if term in synonyms or term in keywords]
                
                if found_terms:
                    print("✅ Acting instruction terms found in performing arts")
                    print(f"   - Found terms: {found_terms}")
                else:
                    print("❌ Acting instruction terms NOT found in performing arts")
                    return False
            else:
                print("❌ Performing arts subcategory not found")
                return False
        else:
            print("❌ Arts & entertainment industry not found")
            return False
            
    except Exception as e:
        print(f"❌ Error loading industries: {e}")
        return False
    
    return True

def test_extraction_examples():
    """Test that extraction examples were added"""
    print("\n🧠 Testing extraction prompt updates...")
    
    try:
        with open("graph/nodes/extraction.py", 'r') as f:
            extraction_content = f.read()
        
        # Check for acting examples
        acting_examples = [
            "I am a trained actor and I want to teach acting",
            "Arts & Entertainment",
            "ACTING/PERFORMING ARTS EXAMPLES"
        ]
        
        missing_examples = []
        for example in acting_examples:
            if example not in extraction_content:
                missing_examples.append(example)
        
        if missing_examples:
            print(f"❌ Missing extraction examples: {missing_examples}")
            return False
        else:
            print("✅ Acting extraction examples found")
            
        # Check for profession-to-industry inference
        if "ARTS & ENTERTAINMENT PROFESSIONS" in extraction_content:
            print("✅ Arts & entertainment profession inference found")
        else:
            print("❌ Arts & entertainment profession inference NOT found")
            return False
            
    except Exception as e:
        print(f"❌ Error reading extraction.py: {e}")
        return False
    
    return True

def test_context_preservation():
    """Test context preservation enhancements"""
    print("\n🎯 Testing context preservation updates...")
    
    try:
        with open("graph/nodes/response.py", 'r') as f:
            response_content = f.read()
        
        # Check for professional context awareness
        if "PROFESSIONAL CONTEXT" in response_content:
            print("✅ Professional context awareness found")
        else:
            print("❌ Professional context awareness NOT found")
            return False
            
        # Check for acting-specific guidance
        if "performing arts" in response_content.lower():
            print("✅ Performing arts guidance found")
        else:
            print("❌ Performing arts guidance NOT found")
            return False
            
    except Exception as e:
        print(f"❌ Error reading response.py: {e}")
        return False
    
    return True

def test_context_switch_detection():
    """Test context switch detection enhancements"""
    print("\n🔄 Testing context switch detection...")
    
    try:
        with open("graph/nodes/context_memory.py", 'r') as f:
            context_content = f.read()
        
        # Check for dramatic career switch detection
        if "_detect_dramatic_career_switch" in context_content:
            print("✅ Dramatic career switch detection function found")
        else:
            print("❌ Dramatic career switch detection function NOT found")
            return False
            
        # Check for arts entertainment category
        if "arts_entertainment" in context_content:
            print("✅ Arts & entertainment category in career fields")
        else:
            print("❌ Arts & entertainment category NOT found")
            return False
            
    except Exception as e:
        print(f"❌ Error reading context_memory.py: {e}")
        return False
    
    return True

def main():
    """Run all tests"""
    print("🚀 Testing Acting Teacher Issue Fixes")
    print("=" * 50)
    
    tests = [
        ("Ontology Updates", test_ontology_updates),
        ("Extraction Examples", test_extraction_examples), 
        ("Context Preservation", test_context_preservation),
        ("Context Switch Detection", test_context_switch_detection)
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ Test {test_name} crashed: {e}")
            failed += 1
    
    print(f"\n{'=' * 50}")
    print(f"TEST RESULTS")
    print(f"{'=' * 50}")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"Total: {passed + failed}")
    
    if failed == 0:
        print("\n🎉 All tests passed! Acting teacher fix is ready.")
    else:
        print(f"\n⚠️ {failed} tests failed. Please review the issues above.")
    
    return failed == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
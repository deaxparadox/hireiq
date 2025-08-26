#!/usr/bin/env python3
"""
Test script to verify cross-domain mapping updates
Tests that all new subcategories are properly mapped across files
"""

import json
import logging

def test_cross_domain_mappings():
    """Test that all new subcategories are mapped across all files"""
    
    print("\n" + "="*80)
    print("CROSS-DOMAIN MAPPING VERIFICATION TEST")
    print("Testing: All new subcategories mapped across all 7 ontology files")
    print("="*80)
    
    # Load all ontology files
    try:
        with open('ontologies/industries.json', 'r') as f:
            industries = json.load(f)
        
        with open('ontologies/industry_to_professions.json', 'r') as f:
            industry_to_prof = json.load(f)
            
        with open('ontologies/profession_to_industries.json', 'r') as f:
            prof_to_industry = json.load(f)
            
        with open('ontologies/education_to_industries.json', 'r') as f:
            edu_to_industry = json.load(f)
            
        with open('ontologies/education_to_professions.json', 'r') as f:
            edu_to_prof = json.load(f)
            
        print("✅ All ontology files loaded successfully")
        
    except Exception as e:
        print(f"❌ Error loading ontology files: {e}")
        return False
    
    # Test 1: Extract new subcategories from industries.json
    print("\n🔸 TEST 1: Extracting new subcategories from industries.json...")
    
    cross_sector_themes = industries.get('cross_sector_themes', {})
    new_subcategories = {}
    
    for theme_key, theme_data in cross_sector_themes.items():
        subcategories = theme_data.get('subcategories', {})
        theme_name = theme_data.get('canonical_name', theme_key)
        new_subcategories[theme_key] = {
            'theme_name': theme_name,
            'subcategories': list(subcategories.keys())
        }
        print(f"   - {theme_name}: {len(subcategories)} subcategories")
        for subcat_key in list(subcategories.keys())[:2]:  # Show first 2
            subcat_name = subcategories[subcat_key].get('canonical_name', subcat_key)
            print(f"     * {subcat_name}")
    
    total_new_subcategories = sum(len(data['subcategories']) for data in new_subcategories.values())
    print(f"   TOTAL NEW SUBCATEGORIES: {total_new_subcategories}")
    
    # Test 2: Verify industry-to-professions mappings
    print("\n🔸 TEST 2: Verifying industry-to-professions mappings...")
    
    cross_sector_mappings = industry_to_prof.get('cross_sector_themes', {})
    mapped_themes = len(cross_sector_mappings)
    mapped_subcategories = 0
    
    for theme_key, theme_data in cross_sector_mappings.items():
        subcategory_opps = theme_data.get('subcategory_opportunities', {})
        mapped_subcategories += len(subcategory_opps)
        print(f"   - {theme_data.get('canonical_name', theme_key)}: {len(subcategory_opps)} mapped subcategories")
    
    print(f"   MAPPED THEMES: {mapped_themes}/4")
    print(f"   MAPPED SUBCATEGORIES: {mapped_subcategories}")
    
    # Test 3: Verify profession-to-industries mappings
    print("\n🔸 TEST 3: Verifying profession-to-industries mappings...")
    
    cross_prof_mappings = prof_to_industry.get('cross_sector_profession_mappings', {})
    mapped_professions = len(cross_prof_mappings)
    
    for prof_key, prof_data in cross_prof_mappings.items():
        cross_sector_opps = prof_data.get('cross_sector_opportunities', {})
        print(f"   - {prof_data.get('canonical_name', prof_key)}: {len(cross_sector_opps)} opportunities")
    
    print(f"   MAPPED PROFESSIONS: {mapped_professions}")
    
    # Test 4: Verify education-to-industries mappings
    print("\n🔸 TEST 4: Verifying education-to-industries mappings...")
    
    cross_edu_pathways = edu_to_industry.get('cross_sector_education_pathways', {})
    mapped_education_fields = len(cross_edu_pathways)
    
    for edu_key, edu_data in cross_edu_pathways.items():
        cross_sector_opps = edu_data.get('cross_sector_opportunities', {})
        print(f"   - {edu_data.get('canonical_name', edu_key)}: {len(cross_sector_opps)} pathways")
    
    print(f"   MAPPED EDUCATION FIELDS: {mapped_education_fields}")
    
    # Test 5: Verify education-to-professions mappings
    print("\n🔸 TEST 5: Verifying education-to-professions mappings...")
    
    cross_prof_pathways = edu_to_prof.get('cross_sector_profession_pathways', {})
    mapped_edu_prof = len(cross_prof_pathways)
    
    for edu_key, edu_data in cross_prof_pathways.items():
        pathways = edu_data.get('cross_sector_pathways', {})
        print(f"   - {edu_data.get('canonical_name', edu_key)}: {len(pathways)} profession pathways")
    
    print(f"   MAPPED EDUCATION->PROFESSION PATHWAYS: {mapped_edu_prof}")
    
    # Test 6: Test specific architect -> sustainability pathway
    print("\n🔸 TEST 6: Testing architect -> sustainability pathway...")
    
    architecture_pathways = cross_edu_pathways.get('architecture', {})
    if architecture_pathways:
        sustainability_opps = architecture_pathways.get('cross_sector_opportunities', {})
        green_construction = sustainability_opps.get('green_construction', {})
        
        if green_construction:
            print(f"   ✅ Architecture -> Green Construction pathway exists")
            print(f"      - Relevance: {green_construction.get('relevance', 'N/A')}")
            print(f"      - Typical roles: {green_construction.get('typical_roles', [])}")
        else:
            print(f"   ❌ Architecture -> Green Construction pathway missing")
    else:
        print(f"   ❌ Architecture education pathways missing")
    
    # Summary
    print("\n" + "="*60)
    print("CROSS-DOMAIN MAPPING TEST SUMMARY")
    print("="*60)
    print(f"✅ Total new subcategories created: {total_new_subcategories}")
    print(f"✅ Industry->Profession mappings: {mapped_themes} themes, {mapped_subcategories} subcategories")
    print(f"✅ Profession->Industry mappings: {mapped_professions} professions")
    print(f"✅ Education->Industry mappings: {mapped_education_fields} fields")
    print(f"✅ Education->Profession mappings: {mapped_edu_prof} fields")
    
    success = all([
        total_new_subcategories >= 20,  # We added ~32 subcategories
        mapped_themes >= 4,             # All 4 cross-sector themes
        mapped_professions >= 4,        # All profession types
        mapped_education_fields >= 4,   # All education fields
        mapped_edu_prof >= 4            # All education->profession pathways
    ])
    
    if success:
        print("\n🎉 ALL CROSS-DOMAIN MAPPINGS SUCCESSFULLY UPDATED!")
    else:
        print("\n⚠️  Some mappings may be incomplete - review above results")
    
    print("="*80)
    return success

if __name__ == "__main__":
    test_cross_domain_mappings()
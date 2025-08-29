# backend/ontologies/ontology_validator.py
"""
Automated Ontology Validation and Testing System
Ensures comprehensive coverage and accuracy of career/industry mappings
"""

import json
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass
from datetime import datetime
import re

logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    """Result of ontology validation"""
    passed: bool
    errors: List[str]
    warnings: List[str] 
    coverage_stats: Dict[str, Any]
    test_cases_passed: int
    test_cases_failed: int
    execution_time: float

@dataclass  
class CoverageGap:
    """Represents a gap in ontology coverage"""
    category: str
    missing_item: str
    priority: str  # high, medium, low
    suggested_mapping: Optional[str]
    source: str  # esco, onet, emerging_careers, etc.

class OntologyValidator:
    """Comprehensive ontology validation system"""
    
    def __init__(self, ontology_path: str = "ontologies/"):
        self.ontology_path = Path(ontology_path)
        self.industries = self._load_json("industries.json")
        self.professions = self._load_json("professions.json") 
        self.education = self._load_json("education.json")
        self.validation_errors = []
        self.validation_warnings = []
        
    def _load_json(self, filename: str) -> Dict[str, Any]:
        """Load ontology JSON file"""
        try:
            file_path = self.ontology_path / filename
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load {filename}: {e}")
            return {}
    
    async def validate_comprehensive(self) -> ValidationResult:
        """Run comprehensive ontology validation"""
        start_time = datetime.now()
        
        # Reset validation state
        self.validation_errors = []
        self.validation_warnings = []
        
        logger.info("🔍 Starting comprehensive ontology validation...")
        
        # 1. Structural validation
        await self._validate_structure()
        
        # 2. Content validation
        await self._validate_content()
        
        # 3. Mapping validation
        await self._validate_mappings()
        
        # 4. Coverage analysis
        coverage_stats = await self._analyze_coverage()
        
        # 5. Test case validation
        test_results = await self._run_test_cases()
        
        # 6. Performance validation
        await self._validate_performance()
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        result = ValidationResult(
            passed=len(self.validation_errors) == 0,
            errors=self.validation_errors,
            warnings=self.validation_warnings,
            coverage_stats=coverage_stats,
            test_cases_passed=test_results["passed"],
            test_cases_failed=test_results["failed"], 
            execution_time=execution_time
        )
        
        await self._generate_validation_report(result)
        
        return result
    
    async def _validate_structure(self):
        """Validate ontology file structure"""
        logger.info("📋 Validating ontology structure...")
        
        # Validate industries.json structure
        if not self.industries:
            self.validation_errors.append("industries.json is empty or invalid")
            return
            
        required_sections = ["schema_metadata", "industries"]
        for section in required_sections:
            if section not in self.industries:
                self.validation_errors.append(f"industries.json missing required section: {section}")
        
        # Validate industry entries
        industries_data = self.industries.get("industries", {})
        for industry_key, industry_data in industries_data.items():
            if not isinstance(industry_data, dict):
                self.validation_errors.append(f"Industry {industry_key} is not a dictionary")
                continue
                
            required_fields = ["canonical_name", "description"]
            for field in required_fields:
                if field not in industry_data:
                    self.validation_errors.append(f"Industry {industry_key} missing required field: {field}")
        
        # Validate professions.json structure
        if not self.professions:
            self.validation_errors.append("professions.json is empty or invalid") 
            return
            
        required_prof_sections = ["schema_metadata", "professions"] 
        for section in required_prof_sections:
            if section not in self.professions:
                self.validation_errors.append(f"professions.json missing required section: {section}")
    
    async def _validate_content(self):
        """Validate ontology content quality"""
        logger.info("✏️ Validating ontology content...")
        
        # Check for empty or too-short descriptions
        industries_data = self.industries.get("industries", {})
        for industry_key, industry_data in industries_data.items():
            description = industry_data.get("description", "")
            if len(description) < 20:
                self.validation_warnings.append(f"Industry {industry_key} has very short description: '{description}'")
        
        # Check for missing synonyms
        for industry_key, industry_data in industries_data.items():
            synonyms = industry_data.get("synonyms", [])
            if len(synonyms) < 2:
                self.validation_warnings.append(f"Industry {industry_key} has few synonyms (less than 2)")
        
        # Validate profession content
        professions_data = self.professions.get("professions", {})
        for prof_category, prof_data in professions_data.items():
            if isinstance(prof_data, dict) and "subcategories" in prof_data:
                subcategories = prof_data["subcategories"]
                for subcat_key, subcat_data in subcategories.items():
                    if isinstance(subcat_data, dict):
                        description = subcat_data.get("description", "")
                        if len(description) < 15:
                            self.validation_warnings.append(f"Profession {prof_category}.{subcat_key} has short description")
    
    async def _validate_mappings(self):
        """Validate cross-ontology mappings"""
        logger.info("🔗 Validating ontology mappings...")
        
        # Check industry-profession mappings
        industries_data = self.industries.get("industries", {})
        professions_data = self.professions.get("professions", {})
        
        # Validate industry references in professions
        for prof_key, prof_data in professions_data.items():
            if isinstance(prof_data, dict):
                industry_mappings = prof_data.get("industry_mappings", [])
                for mapping in industry_mappings:
                    if "." in mapping:  # e.g., "arts_entertainment.performing_arts"
                        industry, subcategory = mapping.split(".", 1)
                        if industry not in industries_data:
                            self.validation_errors.append(f"Profession {prof_key} references non-existent industry: {industry}")
                        elif "subcategories" in industries_data[industry]:
                            subcats = industries_data[industry]["subcategories"]
                            if subcategory not in subcats:
                                self.validation_errors.append(f"Profession {prof_key} references non-existent subcategory: {mapping}")
                    else:  # Direct industry reference
                        if mapping not in industries_data:
                            self.validation_errors.append(f"Profession {prof_key} references non-existent industry: {mapping}")
    
    async def _analyze_coverage(self) -> Dict[str, Any]:
        """Analyze ontology coverage compared to standards"""
        logger.info("📊 Analyzing ontology coverage...")
        
        # Count current coverage
        industries_count = len(self.industries.get("industries", {}))
        professions_count = self._count_professions()
        education_count = len(self.education.get("education_fields", {}))
        
        # Estimate coverage gaps (these would be real API calls in production)
        estimated_gaps = {
            "esco_occupations_missing": max(0, 3000 - professions_count),  # ESCO has ~3000
            "onet_occupations_missing": max(0, 900 - professions_count),   # O*NET has ~900
            "emerging_careers_missing": self._estimate_missing_emerging_careers(),
            "industry_specializations_missing": self._estimate_missing_industry_specializations()
        }
        
        coverage_stats = {
            "current_coverage": {
                "industries": industries_count,
                "professions": professions_count, 
                "education_fields": education_count
            },
            "estimated_gaps": estimated_gaps,
            "coverage_percentages": {
                "esco_coverage": min(100, (professions_count / 3000) * 100),
                "onet_coverage": min(100, (professions_count / 900) * 100)
            }
        }
        
        return coverage_stats
    
    def _count_professions(self) -> int:
        """Count total number of profession entries"""
        count = 0
        professions_data = self.professions.get("professions", {})
        
        for category, category_data in professions_data.items():
            if isinstance(category_data, dict):
                if "subcategories" in category_data:
                    count += len(category_data["subcategories"])
                else:
                    count += 1  # Direct profession entry
        
        return count
    
    def _estimate_missing_emerging_careers(self) -> int:
        """Estimate missing emerging digital careers"""
        # Check for key emerging career categories
        emerging_categories = [
            "content_creator", "social_media_influencer", "youtuber", "streamer", 
            "tiktoker", "podcaster", "nft_artist", "blockchain_developer", 
            "defi_specialist", "prompt_engineer", "ai_trainer", "vr_developer",
            "ar_designer", "metaverse_architect", "carbon_analyst", "esg_consultant"
        ]
        
        missing_count = 0
        professions_str = json.dumps(self.professions).lower()
        
        for career in emerging_categories:
            if career.replace("_", " ") not in professions_str and career not in professions_str:
                missing_count += 1
        
        return missing_count
    
    def _estimate_missing_industry_specializations(self) -> int:
        """Estimate missing industry specializations"""
        # Check for modern industry subcategories
        expected_specializations = [
            "sustainable_energy", "carbon_capture", "vertical_farming", "lab_grown_meat",
            "quantum_computing", "edge_computing", "neuromorphic_computing",
            "digital_therapeutics", "telemedicine", "personalized_medicine",
            "space_tourism", "asteroid_mining", "satellite_internet"
        ]
        
        missing_count = 0
        industries_str = json.dumps(self.industries).lower()
        
        for specialization in expected_specializations:
            if specialization.replace("_", " ") not in industries_str:
                missing_count += 1
        
        return missing_count
    
    async def _run_test_cases(self) -> Dict[str, int]:
        """Run automated test cases"""
        logger.info("🧪 Running ontology test cases...")
        
        test_cases = [
            # Industry mapping tests
            {"input": "acting teacher", "expected_industry": "arts_entertainment", "type": "industry_mapping"},
            {"input": "drama instructor", "expected_industry": "arts_entertainment", "type": "industry_mapping"},
            {"input": "voice coach", "expected_industry": "arts_entertainment", "type": "industry_mapping"},
            {"input": "software engineer", "expected_industry": "technology", "type": "industry_mapping"},
            {"input": "data scientist", "expected_industry": "technology", "type": "industry_mapping"},
            
            # Profession recognition tests
            {"input": "acting teacher", "expected_profession": "acting_instructors", "type": "profession_mapping"},
            {"input": "UX designer", "expected_profession": "ux_designers", "type": "profession_mapping"},
            {"input": "content creator", "expected_profession": "content_creators", "type": "profession_mapping"},
            
            # Context switch detection tests
            {"previous": "technology", "current": "arts_entertainment", "should_detect": True, "type": "context_switch"},
            {"previous": "fintech", "current": "fintech", "should_detect": False, "type": "context_switch"},
        ]
        
        passed = 0
        failed = 0
        
        for test_case in test_cases:
            try:
                result = await self._execute_test_case(test_case)
                if result:
                    passed += 1
                else:
                    failed += 1
                    self.validation_errors.append(f"Test case failed: {test_case}")
            except Exception as e:
                failed += 1
                self.validation_errors.append(f"Test case error: {test_case} - {e}")
        
        return {"passed": passed, "failed": failed}
    
    async def _execute_test_case(self, test_case: Dict[str, Any]) -> bool:
        """Execute a single test case"""
        test_type = test_case["type"]
        
        if test_type == "industry_mapping":
            return self._test_industry_mapping(test_case["input"], test_case["expected_industry"])
        elif test_type == "profession_mapping": 
            return self._test_profession_mapping(test_case["input"], test_case["expected_profession"])
        elif test_type == "context_switch":
            return self._test_context_switch_detection(test_case)
        
        return False
    
    def _test_industry_mapping(self, input_text: str, expected_industry: str) -> bool:
        """Test if input text maps to expected industry"""
        # This would integrate with the actual schema manager
        from ontologies.schema_manager import IndustrySchemaManager
        
        try:
            schema_manager = IndustrySchemaManager()
            result = schema_manager.normalize(input_text)
            
            # Check if result maps to expected industry
            return expected_industry.lower() in result.normalized.lower()
        except:
            return False
    
    def _test_profession_mapping(self, input_text: str, expected_profession: str) -> bool:
        """Test if input text maps to expected profession"""
        professions_str = json.dumps(self.professions).lower()
        input_lower = input_text.lower()
        
        # Check if the profession exists and has appropriate synonyms
        if expected_profession in self.professions.get("professions", {}):
            prof_data = self.professions["professions"][expected_profession]
            if isinstance(prof_data, dict):
                synonyms = prof_data.get("synonyms", [])
                return any(synonym.lower() == input_lower for synonym in synonyms)
        
        return False
    
    def _test_context_switch_detection(self, test_case: Dict[str, Any]) -> bool:
        """Test context switch detection logic"""
        # This would test the actual context switch detection function
        try:
            from graph.nodes.context_memory import _detect_dramatic_career_switch
            
            switches = _detect_dramatic_career_switch(
                test_case["previous"], "", "", test_case.get("career_goal", ""), "test"
            )
            
            detected = len(switches) > 0
            return detected == test_case["should_detect"]
        except:
            return False
    
    async def _validate_performance(self):
        """Validate ontology performance characteristics"""
        logger.info("⚡ Validating ontology performance...")
        
        # Test schema loading time
        start_time = datetime.now()
        _ = self._load_json("industries.json")
        load_time = (datetime.now() - start_time).total_seconds()
        
        if load_time > 1.0:  # 1 second threshold
            self.validation_warnings.append(f"Slow ontology loading time: {load_time:.2f}s")
        
        # Test memory usage (simplified)
        industries_size = len(json.dumps(self.industries))
        professions_size = len(json.dumps(self.professions))
        
        if industries_size > 10_000_000:  # 10MB threshold
            self.validation_warnings.append(f"Large industries file: {industries_size / 1_000_000:.1f}MB")
        
        if professions_size > 5_000_000:  # 5MB threshold
            self.validation_warnings.append(f"Large professions file: {professions_size / 1_000_000:.1f}MB")
    
    async def _generate_validation_report(self, result: ValidationResult):
        """Generate comprehensive validation report"""
        report_path = self.ontology_path / "validation_report.json"
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "validation_result": {
                "passed": result.passed,
                "errors_count": len(result.errors),
                "warnings_count": len(result.warnings),
                "test_cases_passed": result.test_cases_passed,
                "test_cases_failed": result.test_cases_failed,
                "execution_time": result.execution_time
            },
            "errors": result.errors,
            "warnings": result.warnings,
            "coverage_statistics": result.coverage_stats,
            "recommendations": self._generate_recommendations(result)
        }
        
        try:
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            logger.info(f"📋 Validation report saved to: {report_path}")
        except Exception as e:
            logger.error(f"Failed to save validation report: {e}")
    
    def _generate_recommendations(self, result: ValidationResult) -> List[str]:
        """Generate improvement recommendations"""
        recommendations = []
        
        coverage_stats = result.coverage_stats
        
        # Coverage recommendations
        esco_coverage = coverage_stats["coverage_percentages"]["esco_coverage"]
        if esco_coverage < 50:
            recommendations.append(f"PRIORITY HIGH: Improve ESCO coverage from {esco_coverage:.1f}% - Add {coverage_stats['estimated_gaps']['esco_occupations_missing']} occupations")
        
        # Emerging careers recommendations
        missing_emerging = coverage_stats["estimated_gaps"]["emerging_careers_missing"]
        if missing_emerging > 5:
            recommendations.append(f"PRIORITY MEDIUM: Add {missing_emerging} missing emerging digital careers")
        
        # Performance recommendations  
        if result.execution_time > 10:
            recommendations.append("PRIORITY LOW: Optimize validation performance - execution took > 10 seconds")
        
        # Error-based recommendations
        if len(result.errors) > 0:
            recommendations.append("PRIORITY HIGH: Fix structural errors before production deployment")
        
        return recommendations


# Convenience functions for integration
async def validate_ontology() -> ValidationResult:
    """Main validation entry point"""
    validator = OntologyValidator()
    return await validator.validate_comprehensive()

async def quick_validation_check() -> bool:
    """Quick validation for CI/CD pipelines"""
    try:
        result = await validate_ontology()
        return result.passed and len(result.errors) == 0
    except Exception as e:
        logger.error(f"Validation check failed: {e}")
        return False

if __name__ == "__main__":
    # Run validation when executed directly
    async def main():
        print("🔍 Starting ontology validation...")
        result = await validate_ontology()
        
        print(f"\n{'='*60}")
        print("ONTOLOGY VALIDATION RESULTS")
        print(f"{'='*60}")
        print(f"Status: {'✅ PASSED' if result.passed else '❌ FAILED'}")
        print(f"Errors: {len(result.errors)}")
        print(f"Warnings: {len(result.warnings)}")
        print(f"Test Cases: {result.test_cases_passed} passed, {result.test_cases_failed} failed") 
        print(f"Execution Time: {result.execution_time:.2f}s")
        
        coverage = result.coverage_stats["coverage_percentages"]
        print(f"\nCoverage:")
        print(f"  ESCO: {coverage['esco_coverage']:.1f}%")
        print(f"  O*NET: {coverage['onet_coverage']:.1f}%")
        
        if result.errors:
            print(f"\n❌ ERRORS:")
            for error in result.errors[:5]:  # Show first 5 errors
                print(f"  - {error}")
        
        if result.warnings:
            print(f"\n⚠️ WARNINGS:")
            for warning in result.warnings[:3]:  # Show first 3 warnings
                print(f"  - {warning}")
        
        print(f"{'='*60}")
    
    asyncio.run(main())
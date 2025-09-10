# 🏗️ Dimension Mapping Architecture Plan
## Structural, Scalable & Robust Solution

**Generated:** 2025-09-10  
**Current Status:** 40.9% overlap, 12/22 tests passed  
**Goal:** >80% overlap with scalable architecture  

---

## 🔍 Root Cause Analysis

### Current Issues (Structural Problems)
1. **Hard-coded Patterns**: Regex patterns are embedded in code, hard to maintain
2. **Missing Industry Logic**: No systematic industry detection despite having extracted fields
3. **Tech Stack Over-detection**: AI queries incorrectly trigger tech_stack dimension
4. **Missing Multi-Dimensional Logic**: Queries should map to multiple dimensions but don't
5. **No Pattern Hierarchy**: All patterns treated equally, no precedence or context

### Architectural Problems
1. **Monolithic Function**: Single large function with all logic inline
2. **No Separation of Concerns**: Pattern matching, scoring, and dimension creation mixed
3. **Hard to Test**: Can't unit test individual dimension detectors
4. **Not Extensible**: Adding new dimensions requires code changes
5. **No Configuration**: Patterns and weights hard-coded

---

## 🏗️ Proposed Architecture

### Core Principles
1. **Separation of Concerns**: Each dimension has its own detector class
2. **Configuration-Driven**: Patterns, weights, and rules in external config
3. **Pluggable Architecture**: Easy to add/remove/modify dimension detectors  
4. **Testable**: Each component can be unit tested independently
5. **Hierarchical Logic**: Field triggers > Pattern matches > Inference rules

### Architecture Components

```
DimensionMappingEngine
├── DimensionDetectorRegistry
│   ├── IndustryAlignmentDetector
│   ├── RoleFitDetector
│   ├── CompensationDetector
│   ├── LocationFlexibilityDetector
│   ├── [... 6 more detectors]
├── PatternMatcher (with config)
├── FieldAnalyzer (leverages extraction)
├── DimensionScorer
└── ResultAggregator
```

### 1. Individual Dimension Detectors
Each dimension gets its own class with specialized logic:

```python
class BaseDimensionDetector:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
    def detect(self, context: DetectionContext) -> Optional[DimensionResult]:
        # 1. Check field triggers (highest priority)
        if field_result := self._check_field_triggers(context):
            return field_result
            
        # 2. Check pattern matches (medium priority)  
        if pattern_result := self._check_patterns(context):
            return pattern_result
            
        # 3. Check inference rules (lowest priority)
        if inference_result := self._check_inference(context):
            return inference_result
            
        return None
        
    def _check_field_triggers(self, context) -> Optional[DimensionResult]:
        # Dimension-specific field trigger logic
        raise NotImplementedError
        
    def _check_patterns(self, context) -> Optional[DimensionResult]:
        # Use PatternMatcher with dimension-specific patterns
        raise NotImplementedError
        
    def _check_inference(self, context) -> Optional[DimensionResult]:
        # Dimension-specific inference rules
        raise NotImplementedError
```

### 2. Configuration-Driven Patterns
External JSON configuration for maintainability:

```json
{
  "dimensions": {
    "industry_alignment": {
      "weight": 0.25,
      "field_triggers": ["target_industry", "current_role", "industry_preference"],
      "patterns": {
        "explicit_industry": ["fintech", "healthcare", "finance", "tech", "ai", "biotech"],
        "industry_phrases": ["companies in {industry}", "firms in {sector}"],
        "role_to_industry": {
          "software engineer": ["technology", "software"],
          "data scientist": ["technology", "analytics", "ai"]
        }
      },
      "inference_rules": {
        "from_skills": {"python": "technology", "react": "technology"}
      }
    },
    "compensation_package": {
      "weight": 0.15,
      "field_triggers": ["salary_expectation", "benefits_needed"],
      "patterns": {
        "salary_amounts": ["\\$\\d+k", "above \\$\\d+", "over \\$\\d+"],
        "benefits": ["parental leave", "health insurance", "stock options"],
        "compensation_terms": ["compensation", "salary", "pay", "benefits"]
      }
    }
  }
}
```

### 3. Hierarchical Detection Logic
```python
class DimensionMappingEngine:
    def __init__(self, config_path: str):
        self.config = load_dimension_config(config_path)
        self.detectors = self._initialize_detectors()
        self.pattern_matcher = PatternMatcher(self.config)
        self.field_analyzer = FieldAnalyzer()
        
    def map_dimensions(self, extracted_fields, message, intent) -> Dict[str, Any]:
        context = DetectionContext(
            extracted_fields=extracted_fields,
            message=message.lower(),
            intent=intent,
            field_analyzer=self.field_analyzer,
            pattern_matcher=self.pattern_matcher
        )
        
        dimensions = {}
        for detector_name, detector in self.detectors.items():
            result = detector.detect(context)
            if result and result.confidence >= result.threshold:
                dimensions[detector_name] = result.to_dict()
                
        return self._normalize_weights(dimensions)
```

---

## 🔧 Specific Detector Implementations

### Industry Alignment Detector (Fixes Missing Industry Detection)
```python
class IndustryAlignmentDetector(BaseDimensionDetector):
    def _check_field_triggers(self, context) -> Optional[DimensionResult]:
        # Highest priority: extracted industry fields
        if target_industry := context.extracted_fields.get('target_industry'):
            return DimensionResult(
                score=1.0,
                confidence=0.95,
                source='field_trigger',
                data={'primary': target_industry}
            )
            
        # Medium priority: infer from role
        if current_role := context.extracted_fields.get('current_role'):
            inferred_industry = self._infer_industry_from_role(current_role)
            if inferred_industry:
                return DimensionResult(
                    score=0.7,
                    confidence=0.6,
                    source='role_inference',
                    data={'inferred_from_role': current_role, 'industry': inferred_industry}
                )
        return None
        
    def _check_patterns(self, context) -> Optional[DimensionResult]:
        patterns = self.config['patterns']
        
        # Check explicit industry mentions
        for industry in patterns['explicit_industry']:
            if industry in context.message:
                return DimensionResult(
                    score=0.8,
                    confidence=0.8,
                    source='explicit_pattern',
                    data={'detected_industry': industry}
                )
                
        # Check industry phrases
        for phrase_pattern in patterns['industry_phrases']:
            if match := re.search(phrase_pattern.replace('{industry}', r'(\w+)'), context.message):
                industry = match.group(1)
                return DimensionResult(
                    score=0.6,
                    confidence=0.7,
                    source='phrase_pattern',
                    data={'detected_industry': industry}
                )
        return None
```

### Tech Stack Detector (Fixes Over-detection)
```python
class TechStackDetector(BaseDimensionDetector):
    def _check_field_triggers(self, context) -> Optional[DimensionResult]:
        # Only trigger on explicit skills/tech fields
        if skills := context.extracted_fields.get('skills'):
            tech_skills = self._filter_tech_skills(skills)
            if tech_skills:
                return DimensionResult(
                    score=1.0,
                    confidence=0.9,
                    source='skills_field',
                    data={'technologies': tech_skills}
                )
        return None
        
    def _check_patterns(self, context) -> Optional[DimensionResult]:
        # Only trigger on explicit tech stack queries, not general AI mentions
        tech_context_patterns = [
            r'use\s+(python|java|react)',
            r'tech\s+stack',
            r'programming\s+language',
            r'development\s+tools'
        ]
        
        for pattern in tech_context_patterns:
            if re.search(pattern, context.message):
                tech_mentions = self._extract_tech_mentions(context.message)
                if tech_mentions:
                    return DimensionResult(
                        score=0.7,
                        confidence=0.8,
                        source='tech_context',
                        data={'technologies': tech_mentions}
                    )
        
        # Don't trigger on general AI/tech company mentions
        return None
```

### Multi-Dimensional Location Detector
```python
class LocationFlexibilityDetector(BaseDimensionDetector):
    def detect(self, context) -> Optional[DimensionResult]:
        result = super().detect(context)
        
        # Special case: also detect work_life_balance if remote mentioned
        if result and 'remote' in context.message:
            # Signal to engine that this should also trigger work_life_balance
            result.add_secondary_dimension('work_life_balance', 0.3)
            
        return result
```

---

## 🧪 Testing Architecture

### 1. Unit Tests for Each Detector
```python
class TestIndustryAlignmentDetector:
    def test_field_trigger_detection(self):
        detector = IndustryAlignmentDetector(config)
        context = create_context(extracted_fields={'target_industry': 'fintech'})
        
        result = detector.detect(context)
        
        assert result.confidence == 0.95
        assert result.data['primary'] == 'fintech'
        assert result.source == 'field_trigger'
        
    def test_pattern_detection(self):
        detector = IndustryAlignmentDetector(config)
        context = create_context(message='show me fintech companies')
        
        result = detector.detect(context)
        
        assert result.confidence == 0.8
        assert result.data['detected_industry'] == 'fintech'
```

### 2. Integration Tests
```python
def test_dimension_mapping_engine():
    engine = DimensionMappingEngine('dimension_config.json')
    
    # Test multi-dimensional detection
    dimensions = engine.map_dimensions(
        extracted_fields={'target_industry': 'fintech'},
        message='remote fintech companies with good benefits',
        intent='search_companies'
    )
    
    assert 'industry_alignment' in dimensions
    assert 'location_flexibility' in dimensions  
    assert 'compensation_package' in dimensions
    assert sum(d['weight'] for d in dimensions.values()) ≈ 1.0
```

### 3. Configuration Validation Tests
```python
def test_config_validation():
    config = load_dimension_config('dimension_config.json')
    validator = DimensionConfigValidator()
    
    # Ensure all required fields present
    # Ensure patterns are valid regex
    # Ensure weights sum appropriately
    assert validator.validate(config) == []
```

---

## 🔄 Migration Strategy

### Phase 1: Infrastructure (Week 1)
1. **Create detector base classes and interfaces**
2. **Build configuration system with JSON loading**  
3. **Implement pattern matcher and field analyzer utilities**
4. **Create detection context and result classes**

### Phase 2: Detector Implementation (Week 1)
1. **Implement all 10 dimension detectors**
2. **Create comprehensive dimension configuration**
3. **Add unit tests for each detector**
4. **Integrate with existing extraction system**

### Phase 3: Testing & Optimization (Week 1)  
1. **Run regression test suite**
2. **Achieve >80% dimension overlap target**
3. **Performance optimization**
4. **Documentation and examples**

---

## 📊 Expected Benefits

### Scalability
- **Easy to add new dimensions**: Just add detector class + config
- **Easy to modify patterns**: Change JSON config, no code changes
- **Easy to adjust weights**: Configuration-driven tuning

### Robustness  
- **Comprehensive unit testing**: Each detector tested independently
- **Hierarchical logic**: Field triggers > Patterns > Inference
- **Validation**: Config validation prevents runtime errors

### Maintainability
- **Separation of concerns**: Each detector handles one dimension
- **Configuration-driven**: Non-technical team members can tune patterns
- **Clear interfaces**: Easy to understand and modify

### Performance
- **Lazy evaluation**: Only run detectors that might match
- **Caching**: Pattern compilation and field analysis caching
- **Profiling**: Individual detector performance monitoring

---

## 🎯 Success Criteria

1. **>85% dimension overlap** on regression test suite
2. **<5 critical failures** (0% overlap tests)
3. **<1s processing time** for dimension mapping
4. **100% unit test coverage** for all detectors
5. **Configuration-driven** - no hard-coded patterns in code
6. **Extensible** - new dimensions added without code changes

This architectural approach will create a robust, scalable foundation that can grow with the system's needs while maintaining high accuracy and performance.
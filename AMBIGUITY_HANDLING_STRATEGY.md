# Ambiguity Handling Strategy

## Problem Statement

Career-related natural language contains numerous ambiguous terms that require clarification for accurate matching:

- **Role Ambiguity**: "Analyst" could be Financial, Data, Business, Marketing, etc.
- **Industry Ambiguity**: "Tech" could be Software, Hardware, Biotech, Fintech, etc.  
- **Context Missing**: Role mentioned without target industry
- **Qualification Ambiguity**: "5 years experience" in what exactly?

## Strategic Approach

### **Phase 1: Detection & Flagging** ✅ Implemented

**What We Detect:**
- Ambiguous role terms (analyst, engineer, manager, etc.)
- Ambiguous industry terms (tech, healthcare, finance, etc.)
- Missing industry inference (role provided but no target industry)

**How It Works:**
```python
# Example ambiguity detection result
{
  "field": "current_role",
  "ambiguous_value": "analyst", 
  "possible_values": ["Financial Analyst", "Data Analyst", "Business Analyst"],
  "clarification_needed": "What type of analyst are you?",
  "strategy": "role_disambiguation"
}
```

### **Phase 2: Smart Routing** 🔄 Next Step

**Routing Logic:**
```python
if extraction_result.get("ambiguities"):
    route = "clarification"  # Ask for clarification first
else:
    route = "search"  # Proceed with search
```

### **Phase 3: Clarification Generation** 🔄 Next Step

**Clarification Node Should:**
- Generate specific disambiguation questions
- Offer multiple choice options when helpful
- Provide context to help user choose

**Example Clarifications:**
```
❓ I see you're an analyst - could you specify which type?
   • Financial Analyst (banking, investments)
   • Data Analyst (data science, analytics) 
   • Business Analyst (process improvement)
   • Marketing Analyst (market research)
   • Other: ___________

❓ You mentioned "tech" - which area specifically?
   • Software/SaaS companies
   • Hardware/Electronics  
   • Biotechnology
   • Financial Technology (Fintech)
   • Healthcare Technology
```

### **Phase 4: Context-Aware Resolution** 🔄 Future

**Smart Disambiguation:**
- Use conversation history to resolve ambiguity
- Apply user profile context 
- Learn from previous clarifications

**Examples:**
```python
# Context clues resolution
"I'm a Python developer looking for tech companies"
→ "developer" + "Python" → likely "Software Developer" 
→ "tech" + programming context → likely "Software/SaaS"

# Profile-based resolution  
Previous: user_profile.education = "Computer Science"
Current: "I'm looking for engineering roles"
→ Likely "Software Engineer" not "Mechanical Engineer"
```

## Implementation Strategy

### **Current State** ✅
- ✅ Ambiguity detection mappings defined
- ✅ Ambiguity detection function implemented
- ✅ Extraction returns ambiguity flags
- ✅ Schema updated to include ambiguities

### **Next Steps** 🔄

1. **Update Routing Logic** (backend/graph/nodes/routing.py):
   ```python
   if state.get("extracted_fields", {}).get("ambiguities"):
       return "clarification"
   ```

2. **Enhance Clarification Node** (backend/graph/nodes/clarification.py):
   - Handle ambiguity-specific clarifications
   - Generate multiple choice options
   - Format user-friendly questions

3. **Update Response Templates**:
   - Add disambiguation question templates
   - Include helpful context and examples

### **Future Enhancements** 🔮

1. **Machine Learning Disambiguation**:
   - Train models on user clarification patterns
   - Auto-resolve common ambiguities
   - Confidence-based auto-resolution

2. **External Data Integration**:
   - Job market data for role validation
   - Industry taxonomies for standardization
   - Geographic validation for locations

3. **Progressive Clarification**:
   - Start with broad categories, drill down
   - Remember user preferences across sessions
   - Batch related ambiguities together

## Example User Flows

### **Scenario 1: Ambiguous Role**
```
User: "I'm an analyst looking for companies in Boston"

System: Detects "analyst" ambiguity
→ Routes to clarification
→ "I see you're an analyst - which type specifically?"
→ User clarifies: "Data analyst"  
→ Updates extraction: current_role="Data Analyst", target_industry="Technology"
→ Proceeds with search
```

### **Scenario 2: Missing Industry Context**
```
User: "I'm a consultant looking for remote opportunities"

System: Detects role without industry inference
→ Routes to clarification  
→ "What industry would you like to consult in?"
→ User clarifies: "Management consulting"
→ Updates: target_industry="Management Consulting"
→ Proceeds with search
```

### **Scenario 3: Multiple Ambiguities**
```
User: "I'm a tech manager looking for healthcare companies"

System: Detects ambiguities in both role and industry combination
→ Routes to clarification
→ "I need to clarify a couple things:
   1. What type of manager? (Product, Engineering, Sales...)  
   2. Which area of healthcare? (Biotech, Medical Devices, Digital Health...)"
→ User clarifies both
→ Proceeds with precise search
```

## Success Metrics

- **Clarification Rate**: % of extractions requiring clarification
- **Resolution Rate**: % of ambiguities successfully resolved  
- **User Satisfaction**: Quality of clarification questions
- **Search Precision**: Improved matching after clarification

## Benefits

1. **Higher Precision**: More accurate company matching
2. **Better UX**: Users feel understood and guided
3. **Reduced Frustration**: Fewer irrelevant results
4. **Data Quality**: Cleaner, more structured user profiles
5. **Learning System**: Continuous improvement from clarifications

---

*Document created: 2025-08-22*
*Status: Phase 1 implemented, Phases 2-4 planned*
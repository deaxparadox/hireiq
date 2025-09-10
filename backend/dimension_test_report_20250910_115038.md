
🧪 DIMENSION MAPPING TEST REPORT
================================================================================

📊 SUMMARY STATISTICS
- Total Tests: 22
- Successful Extractions: 22/22 (100.0%)
- Intent Matches: 22/22 (100.0%)
- Average Dimension Overlap: 15.9%
- Average Processing Time: 3.21s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS (0)

2. INTENT MISMATCHES (0)

3. POOR DIMENSION COVERAGE (17)
   📐 Test 2: 0.0% overlap
      Query: Find mission-driven healthcare companies....
      Expected: ['purpose_culture', 'industry_alignment']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 5: 0.0% overlap
      Query: Which fintech firms invest in employee training?...
      Expected: ['career_growth', 'industry_alignment']
      Actual: ['tech_stack']
      Missing: ['industry_alignment', 'career_growth']
      Unexpected: ['tech_stack']
   📐 Test 6: 0.0% overlap
      Query: Show me firms with collaborative management styles...
      Expected: ['leadership_management']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 7: 0.0% overlap
      Query: Stable companies with no recent layoffs....
      Expected: ['company_stability']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 8: 0.0% overlap
      Query: Which companies are known for high-profile clients...
      Expected: ['client_base_projects']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 11: 0.0% overlap
      Query: AI startups with a focus on climate impact....
      Expected: ['industry_alignment', 'impact_values', 'company_stability']
      Actual: ['tech_stack']
      Missing: ['industry_alignment', 'impact_values', 'company_stability']
      Unexpected: ['tech_stack']
   📐 Test 12: 0.0% overlap
      Query: Which companies let you work remote from Spain?...
      Expected: ['location_flexibility']
      Actual: ['tech_stack']
      Missing: ['location_flexibility']
      Unexpected: ['tech_stack']
   📐 Test 13: 0.0% overlap
      Query: Show me companies in finance and healthcare....
      Expected: ['industry_alignment']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 14: 0.0% overlap
      Query: Best firms for career growth and mentorship....
      Expected: ['career_growth', 'leadership_management']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 15: 0.0% overlap
      Query: Which companies have the highest employee satisfac...
      Expected: ['reputation']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 16: 0.0% overlap
      Query: What about companies in renewable energy?...
      Expected: ['industry_alignment']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 17: 0.0% overlap
      Query: I mean specifically ones with strong funding....
      Expected: ['company_stability', 'growth_potential']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 18: 0.0% overlap
      Query: Find law firms with flexible remote policies....
      Expected: ['industry_alignment', 'work_life_balance', 'location_flexibility']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 19: 0.0% overlap
      Query: Are there companies that support parental leave an...
      Expected: ['compensation_package', 'work_life_balance']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 20: 0.0% overlap
      Query: Which companies are good for software engineers in...
      Expected: ['role_fit', 'location_flexibility']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 32: 0.0% overlap
      Query: I'm not sure, maybe fintech or healthcare?...
      Expected: ['industry_alignment']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 47: 0.0% overlap
      Query: I just want to know which companies are fun to wor...
      Expected: ['purpose_culture', 'work_life_balance']
      Actual: []
      Missing: []
      Unexpected: []

📈 DETAILED RESULTS
✅ Test  1: Which companies have the best Glassdoor  | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  1.76s
❌ Test  2: Find mission-driven healthcare companies | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  4.08s
✅ Test  3: List companies that pay software enginee | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  3.12s
✅ Test  4: I want flexible hours and 4-day workweek | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.93s
❌ Test  5: Which fintech firms invest in employee t | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  2.66s
❌ Test  6: Show me firms with collaborative managem | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  4.00s
❌ Test  7: Stable companies with no recent layoffs. | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.34s
❌ Test  8: Which companies are known for high-profi | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.49s
✅ Test  9: Tech firms that use Python and Kubernete | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  1.64s
✅ Test 10: Show me companies with strong DEI progra | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time: 11.68s
❌ Test 11: AI startups with a focus on climate impa | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  4.51s
❌ Test 12: Which companies let you work remote from | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  2.31s
❌ Test 13: Show me companies in finance and healthc | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  0.77s
❌ Test 14: Best firms for career growth and mentors | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.98s
❌ Test 15: Which companies have the highest employe | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  4.39s
❌ Test 16: What about companies in renewable energy | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.06s
❌ Test 17: I mean specifically ones with strong fun | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  3.74s
❌ Test 18: Find law firms with flexible remote poli | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  3.89s
❌ Test 19: Are there companies that support parenta | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  4.17s
❌ Test 20: Which companies are good for software en | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.00s
❌ Test 32: I'm not sure, maybe fintech or healthcar | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.44s
❌ Test 47: I just want to know which companies are  | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  0.68s

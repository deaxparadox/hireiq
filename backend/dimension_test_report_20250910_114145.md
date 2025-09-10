
🧪 DIMENSION MAPPING TEST REPORT
================================================================================

📊 SUMMARY STATISTICS
- Total Tests: 22
- Successful Extractions: 22/22 (100.0%)
- Intent Matches: 21/22 (95.5%)
- Average Dimension Overlap: 45.5%
- Average Processing Time: 3.30s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS (0)

2. INTENT MISMATCHES (1)
   🎯 Test 32: Expected 'search_companies' got 'share_info'
      Query: I'm not sure, maybe fintech or healthcare?...

3. POOR DIMENSION COVERAGE (10)
   📐 Test 3: 0.0% overlap
      Query: List companies that pay software engineers above $...
      Expected: ['compensation_package', 'role_fit']
      Actual: ['industry_alignment']
      Missing: ['compensation_package', 'role_fit']
      Unexpected: ['industry_alignment']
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
   📐 Test 10: 0.0% overlap
      Query: Show me companies with strong DEI programs....
      Expected: ['diversity_inclusion']
      Actual: ['industry_alignment']
      Missing: ['diversity_inclusion']
      Unexpected: ['industry_alignment']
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
   📐 Test 17: 0.0% overlap
      Query: I mean specifically ones with strong funding....
      Expected: ['company_stability', 'growth_potential']
      Actual: []
      Missing: []
      Unexpected: []
   📐 Test 19: 0.0% overlap
      Query: Are there companies that support parental leave an...
      Expected: ['compensation_package', 'work_life_balance']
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
✅ Test  1: Which companies have the best Glassdoor  | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  1.33s
✅ Test  2: Find mission-driven healthcare companies | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  3.40s
❌ Test  3: List companies that pay software enginee | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  2.93s
✅ Test  4: I want flexible hours and 4-day workweek | Intent: search_companies | Dims:  4 | Overlap: 100.0% | Time:  2.77s
✅ Test  5: Which fintech firms invest in employee t | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  2.32s
❌ Test  6: Show me firms with collaborative managem | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.25s
❌ Test  7: Stable companies with no recent layoffs. | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  5.80s
❌ Test  8: Which companies are known for high-profi | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.57s
✅ Test  9: Tech firms that use Python and Kubernete | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.88s
❌ Test 10: Show me companies with strong DEI progra | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time: 12.17s
✅ Test 11: AI startups with a focus on climate impa | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  5.10s
✅ Test 12: Which companies let you work remote from | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  2.05s
✅ Test 13: Show me companies in finance and healthc | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  0.82s
❌ Test 14: Best firms for career growth and mentors | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  2.34s
❌ Test 15: Which companies have the highest employe | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  4.69s
✅ Test 16: What about companies in renewable energy | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  2.15s
❌ Test 17: I mean specifically ones with strong fun | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  4.65s
✅ Test 18: Find law firms with flexible remote poli | Intent: search_companies | Dims:  4 | Overlap: 100.0% | Time:  3.41s
❌ Test 19: Are there companies that support parenta | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  3.65s
✅ Test 20: Which companies are good for software en | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  1.81s
❌ Test 32: I'm not sure, maybe fintech or healthcar | Intent: share_info      | Dims:  1 | Overlap: 100.0% | Time:  3.73s
❌ Test 47: I just want to know which companies are  | Intent: search_companies | Dims:  0 | Overlap:  0.0% | Time:  0.80s


🧪 DIMENSION MAPPING TEST REPORT
================================================================================

📊 SUMMARY STATISTICS
- Total Tests: 22
- Successful Extractions: 22/22 (100.0%)
- Intent Matches: 21/22 (95.5%)
- Average Dimension Overlap: 81.1%
- Average Processing Time: 3.35s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS (0)

2. INTENT MISMATCHES (1)
   🎯 Test 15: Expected 'search_companies' got 'ask_information'
      Query: Which companies have the highest employee satisfac...

3. POOR DIMENSION COVERAGE (2)
   📐 Test 11: 33.3% overlap
      Query: AI startups with a focus on climate impact....
      Expected: ['industry_alignment', 'impact_values', 'company_stability']
      Actual: ['industry_alignment']
      Missing: ['impact_values', 'company_stability']
      Unexpected: []
   📐 Test 47: 0.0% overlap
      Query: I just want to know which companies are fun to wor...
      Expected: ['purpose_culture', 'work_life_balance']
      Actual: ['industry_alignment']
      Missing: ['purpose_culture', 'work_life_balance']
      Unexpected: ['industry_alignment']

📈 DETAILED RESULTS
✅ Test  1: Which companies have the best Glassdoor  | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  3.40s
✅ Test  2: Find mission-driven healthcare companies | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  5.73s
✅ Test  3: List companies that pay software enginee | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  5.27s
✅ Test  4: I want flexible hours and 4-day workweek | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  2.73s
✅ Test  5: Which fintech firms invest in employee t | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  2.31s
✅ Test  6: Show me firms with collaborative managem | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.17s
✅ Test  7: Stable companies with no recent layoffs. | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  5.23s
✅ Test  8: Which companies are known for high-profi | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.38s
✅ Test  9: Tech firms that use Python and Kubernete | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.48s
✅ Test 10: Show me companies with strong DEI progra | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time: 11.48s
❌ Test 11: AI startups with a focus on climate impa | Intent: search_companies | Dims:  1 | Overlap: 33.3% | Time:  4.80s
✅ Test 12: Which companies let you work remote from | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  1.58s
✅ Test 13: Show me companies in finance and healthc | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  1.49s
✅ Test 14: Best firms for career growth and mentors | Intent: search_companies | Dims:  4 | Overlap: 50.0% | Time:  3.38s
❌ Test 15: Which companies have the highest employe | Intent: ask_information | Dims:  2 | Overlap: 100.0% | Time:  0.99s
✅ Test 16: What about companies in renewable energy | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  3.48s
✅ Test 17: I mean specifically ones with strong fun | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  4.06s
✅ Test 18: Find law firms with flexible remote poli | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  3.14s
✅ Test 19: Are there companies that support parenta | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  2.39s
✅ Test 20: Which companies are good for software en | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  2.05s
✅ Test 32: I'm not sure, maybe fintech or healthcar | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  2.33s
❌ Test 47: I just want to know which companies are  | Intent: search_companies | Dims:  2 | Overlap:  0.0% | Time:  1.74s

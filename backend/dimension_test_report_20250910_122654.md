
🧪 DIMENSION MAPPING TEST REPORT
================================================================================

📊 SUMMARY STATISTICS
- Total Tests: 22
- Successful Extractions: 22/22 (100.0%)
- Intent Matches: 20/22 (90.9%)
- Average Dimension Overlap: 81.1%
- Average Processing Time: 3.24s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS (0)

2. INTENT MISMATCHES (2)
   🎯 Test 15: Expected 'search_companies' got 'ask_information'
      Query: Which companies have the highest employee satisfac...
   🎯 Test 32: Expected 'search_companies' got 'share_info'
      Query: I'm not sure, maybe fintech or healthcare?...

3. POOR DIMENSION COVERAGE (1)
   📐 Test 47: 0.0% overlap
      Query: I just want to know which companies are fun to wor...
      Expected: ['purpose_culture', 'work_life_balance']
      Actual: []
      Missing: []
      Unexpected: []

📈 DETAILED RESULTS
✅ Test  1: Which companies have the best Glassdoor  | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.25s
✅ Test  2: Find mission-driven healthcare companies | Intent: search_companies | Dims:  3 | Overlap: 50.0% | Time:  3.32s
✅ Test  3: List companies that pay software enginee | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  5.39s
✅ Test  4: I want flexible hours and 4-day workweek | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  2.79s
✅ Test  5: Which fintech firms invest in employee t | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  4.06s
✅ Test  6: Show me firms with collaborative managem | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.27s
✅ Test  7: Stable companies with no recent layoffs. | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.56s
✅ Test  8: Which companies are known for high-profi | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  4.00s
✅ Test  9: Tech firms that use Python and Kubernete | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.50s
✅ Test 10: Show me companies with strong DEI progra | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time: 13.13s
✅ Test 11: AI startups with a focus on climate impa | Intent: search_companies | Dims:  2 | Overlap: 66.7% | Time:  4.71s
✅ Test 12: Which companies let you work remote from | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  1.72s
✅ Test 13: Show me companies in finance and healthc | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  1.15s
✅ Test 14: Best firms for career growth and mentors | Intent: search_companies | Dims:  4 | Overlap: 50.0% | Time:  3.65s
❌ Test 15: Which companies have the highest employe | Intent: ask_information | Dims:  2 | Overlap: 100.0% | Time:  0.97s
✅ Test 16: What about companies in renewable energy | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  2.15s
✅ Test 17: I mean specifically ones with strong fun | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  3.75s
✅ Test 18: Find law firms with flexible remote poli | Intent: search_companies | Dims:  2 | Overlap: 66.7% | Time:  3.62s
✅ Test 19: Are there companies that support parenta | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  2.29s
✅ Test 20: Which companies are good for software en | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.93s
❌ Test 32: I'm not sure, maybe fintech or healthcar | Intent: share_info      | Dims:  1 | Overlap: 100.0% | Time:  4.21s
❌ Test 47: I just want to know which companies are  | Intent: search_companies | Dims:  1 | Overlap:  0.0% | Time:  0.77s

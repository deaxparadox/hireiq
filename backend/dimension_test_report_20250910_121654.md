
🧪 DIMENSION MAPPING TEST REPORT
================================================================================

📊 SUMMARY STATISTICS
- Total Tests: 22
- Successful Extractions: 22/22 (100.0%)
- Intent Matches: 21/22 (95.5%)
- Average Dimension Overlap: 81.1%
- Average Processing Time: 3.65s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS (0)

2. INTENT MISMATCHES (1)
   🎯 Test 32: Expected 'search_companies' got 'share_info'
      Query: I'm not sure, maybe fintech or healthcare?...

3. POOR DIMENSION COVERAGE (1)
   📐 Test 47: 0.0% overlap
      Query: I just want to know which companies are fun to wor...
      Expected: ['purpose_culture', 'work_life_balance']
      Actual: ['industry_alignment']
      Missing: ['purpose_culture', 'work_life_balance']
      Unexpected: ['industry_alignment']

📈 DETAILED RESULTS
✅ Test  1: Which companies have the best Glassdoor  | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.35s
✅ Test  2: Find mission-driven healthcare companies | Intent: search_companies | Dims:  3 | Overlap: 50.0% | Time:  3.85s
✅ Test  3: List companies that pay software enginee | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  2.61s
✅ Test  4: I want flexible hours and 4-day workweek | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  3.73s
✅ Test  5: Which fintech firms invest in employee t | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  1.00s
✅ Test  6: Show me firms with collaborative managem | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  1.96s
✅ Test  7: Stable companies with no recent layoffs. | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  5.38s
✅ Test  8: Which companies are known for high-profi | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  3.55s
✅ Test  9: Tech firms that use Python and Kubernete | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.59s
✅ Test 10: Show me companies with strong DEI progra | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time: 13.19s
✅ Test 11: AI startups with a focus on climate impa | Intent: search_companies | Dims:  2 | Overlap: 66.7% | Time:  5.08s
✅ Test 12: Which companies let you work remote from | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  3.00s
✅ Test 13: Show me companies in finance and healthc | Intent: search_companies | Dims:  1 | Overlap: 100.0% | Time:  1.07s
✅ Test 14: Best firms for career growth and mentors | Intent: search_companies | Dims:  4 | Overlap: 50.0% | Time:  2.94s
✅ Test 15: Which companies have the highest employe | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  4.46s
✅ Test 16: What about companies in renewable energy | Intent: search_companies | Dims:  2 | Overlap: 100.0% | Time:  4.13s
✅ Test 17: I mean specifically ones with strong fun | Intent: search_companies | Dims:  1 | Overlap: 50.0% | Time:  7.11s
✅ Test 18: Find law firms with flexible remote poli | Intent: search_companies | Dims:  2 | Overlap: 66.7% | Time:  4.45s
✅ Test 19: Are there companies that support parenta | Intent: search_companies | Dims:  2 | Overlap: 50.0% | Time:  3.39s
✅ Test 20: Which companies are good for software en | Intent: search_companies | Dims:  3 | Overlap: 100.0% | Time:  1.86s
❌ Test 32: I'm not sure, maybe fintech or healthcar | Intent: share_info      | Dims:  1 | Overlap: 100.0% | Time:  3.79s
❌ Test 47: I just want to know which companies are  | Intent: search_companies | Dims:  2 | Overlap:  0.0% | Time:  0.86s

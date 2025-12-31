import os
from supabase import create_client

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_ANON_KEY")

supabase = create_client(url, key)

# Check all recruiters
response = supabase.table("recruiters").select("*").execute()

print(f"Total recruiters: {len(response.data)}")
print("\nRecruiters by city:")
cities = {}
for r in response.data:
    city = r.get("city", "Unknown")
    industries = r.get("industries", [])
    cities.setdefault(city, []).append({
        "name": r["name"],
        "industries": industries
    })

for city, recs in sorted(cities.items()):
    print(f"\n{city}:")
    for r in recs:
        print(f"  - {r['name']}: {r['industries']}")

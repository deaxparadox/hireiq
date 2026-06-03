"""Fix multi-level entries with zero IC2 required_skills (dedup side-effect)."""

import json
import sys
import time
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import google.generativeai as genai
from config.settings import settings

genai.configure(api_key=settings.google_api_key)
_model = genai.GenerativeModel("gemini-2.5-flash")

ONTOLOGY_PATH = Path(__file__).resolve().parent.parent / "ontologies" / "skill_profession_mappings.json"

PROMPT_TEMPLATE = """For the profession "{canonical_name}", list the 15 most important technical and professional skills that practitioners actually use day-to-day.

Rules:
- Only include skills directly relevant to THIS specific profession
- Do NOT include generic soft skills (communication, teamwork, time management) unless they are THE core differentiator
- Do NOT include cloud certifications (AWS Solutions Architect, Google Data Engineer, etc.) unless this IS a cloud role
- Do NOT include recruiting/HR skills (Sourcing, Lever, Leveling) unless this IS an HR role
- Include tools, technologies, methodologies, and domain knowledge specific to this profession
- Categorize each as "required" (must-have for the role) or "preferred" (nice-to-have, differentiator)
- Rate importance: "critical" (can't do the job without it), "high" (expected), "medium" (helpful)

Return ONLY valid JSON, no markdown fences:
{{
  "required_skills": [
    {{"name": "SkillName", "importance": "critical|high|medium"}}
  ],
  "preferred_skills": [
    {{"name": "SkillName", "importance": "high|medium"}}
  ]
}}"""


def clean_skill_name(name):
    name = re.sub(r"\s*\(e\.g\..*?\)", "", name)
    name = re.sub(r"\s*\(.*?\)", "", name)
    return name.rstrip(":").strip()


def _make_slug(name: str) -> str:
    s = name.strip()
    s = s.replace("C++", "c_plus_plus").replace("c++", "c_plus_plus")
    s = s.replace("C#", "c_sharp").replace("c#", "c_sharp")
    s = s.replace(".NET", "dot_net").replace(".net", "dot_net")
    s = s.lower()
    s = re.sub(r'\.js\b', '_js', s)
    s = re.sub(r'\.ts\b', '_ts', s)
    s = re.sub(r'\.py\b', '_py', s)
    s = s.replace('.', '_')
    s = re.sub(r'[\s\-/\\&]+', '_', s)
    s = re.sub(r'[^a-z0-9_]', '', s)
    s = re.sub(r'_+', '_', s)
    s = s.strip('_')
    return s or "unnamed_skill"


def call_gemini(canonical_name):
    prompt = PROMPT_TEMPLATE.format(canonical_name=canonical_name)
    response = _model.generate_content(prompt)
    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()
    return json.loads(text)


def main():
    data = json.loads(ONTOLOGY_PATH.read_text())
    mappings = data["mappings"]

    targets = []
    for key, entry in mappings.items():
        levels = entry.get("career_levels", {})
        if len(levels) > 1 and "IC2" in levels:
            ic2 = levels["IC2"]
            req = ic2.get("required_skills", [])
            if len(req) == 0:
                targets.append(key)

    print(f"Found {len(targets)} multi-level entries with zero IC2 required_skills")
    print(f"Regenerating IC2 level for each...")
    sys.stdout.flush()

    success = 0
    failed = []
    for i, key in enumerate(sorted(targets)):
        entry = mappings[key]
        canonical_name = entry.get("canonical_name", key.replace("_", " ").title())
        try:
            skills_data = call_gemini(canonical_name)
            required = []
            for j, s in enumerate(skills_data.get("required_skills", [])):
                name = clean_skill_name(s["name"])
                required.append({
                    "min_proficiency": "intermediate" if s.get("importance") == "critical" else "basic",
                    "importance": s.get("importance", "high"),
                    "to_name": name,
                    "to_key": _make_slug(name),
                })
            preferred = []
            for j, s in enumerate(skills_data.get("preferred_skills", [])):
                name = clean_skill_name(s["name"])
                preferred.append({
                    "min_proficiency": "basic",
                    "importance": s.get("importance", "medium"),
                    "to_name": name,
                    "to_key": _make_slug(name),
                })
            entry["career_levels"]["IC2"]["required_skills"] = required
            entry["career_levels"]["IC2"]["preferred_skills"] = preferred
            entry["career_levels"]["IC2"]["nice_to_have_skills"] = []
            success += 1
            print(f"  [{i+1}/{len(targets)}] {canonical_name} -> {len(required)} required, {len(preferred)} preferred")
            sys.stdout.flush()
        except Exception as e:
            print(f"  FAILED {key}: {e}")
            sys.stdout.flush()
            failed.append(key)
        time.sleep(0.5)

    print(f"\nDone: {success} success, {len(failed)} failed")
    if failed:
        print(f"Failed: {failed}")

    with open(ONTOLOGY_PATH, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved to {ONTOLOGY_PATH}")


if __name__ == "__main__":
    main()

"""Static templates mapping the 8 voicebot assessment dimensions to human-readable copy.

Used by generate_persona_summary() to build the interview_profile block without any LLM call.
Keys must match the column names in the user_assessments Supabase table.
"""

DIMENSION_TEMPLATES: dict[str, dict[str, str]] = {
    "communication_clarity": {
        "strength_label": "Clear communication",
        "strength_desc": "You explain complex topics in a structured, easy-to-follow way.",
        "weak_label": "Sharpen clarity",
        "weak_diagnosis": "Your responses could be more structured and concise.",
        "weak_tip": "Practice the 'bottom line up front' technique — lead with the conclusion, then support with details.",
        "recruiter_strength": "Clear communicator under pressure",
        "recruiter_concern": "Could structure responses more concisely.",
    },
    "technical_depth": {
        "strength_label": "Deep technical knowledge",
        "strength_desc": "You demonstrate real understanding of technical concepts, not just surface-level familiarity.",
        "weak_label": "Deepen technical fluency",
        "weak_diagnosis": "You mention technologies but don't demonstrate how you've applied them.",
        "weak_tip": "For each tech you mention, prepare a specific example of a problem you solved with it.",
        "recruiter_strength": "Deep hands-on technical ability",
        "recruiter_concern": "May describe tools without demonstrating applied depth.",
    },
    "domain_expertise": {
        "strength_label": "Strong domain expertise",
        "strength_desc": "You show deep knowledge of your industry and how things work in practice.",
        "weak_label": "Build domain depth",
        "weak_diagnosis": "Your industry knowledge seems broad but not deep.",
        "weak_tip": "Read industry reports and follow thought leaders in your target sector.",
        "recruiter_strength": "Strong industry knowledge",
        "recruiter_concern": "Industry knowledge may be broad but shallow.",
    },
    "problem_solving_rigor": {
        "strength_label": "Structured problem solver",
        "strength_desc": "You approach problems methodically and show clear reasoning.",
        "weak_label": "Structure your problem-solving",
        "weak_diagnosis": "You jump to solutions without showing your reasoning process.",
        "weak_tip": "Use frameworks: define the problem, break it down, evaluate options, then recommend.",
        "recruiter_strength": "Structured, methodical problem solver",
        "recruiter_concern": "Tends to jump to solutions without showing reasoning.",
    },
    "ownership_accountability": {
        "strength_label": "Strong ownership",
        "strength_desc": "You consistently highlight what you led and delivered, not just what the team did.",
        "weak_label": "Show more ownership",
        "weak_diagnosis": "You describe team efforts but don't clarify your specific contribution.",
        "weak_tip": "Replace 'we did X' with 'I led X, which resulted in Y'.",
        "recruiter_strength": "Strong ownership of outcomes",
        "recruiter_concern": "Tends to describe team efforts more than personal contribution.",
    },
    "experience_consistency": {
        "strength_label": "Consistent track record",
        "strength_desc": "Your experience claims align well and tell a coherent career story.",
        "weak_label": "Tighten your narrative",
        "weak_diagnosis": "Some of your experience descriptions seem inconsistent or unclear.",
        "weak_tip": "Prepare a clear 2-minute career story that explains each transition logically.",
        "recruiter_strength": "Coherent career narrative",
        "recruiter_concern": "Career story has some inconsistencies to probe.",
    },
    "impact_evidence": {
        "strength_label": "Evidence-driven",
        "strength_desc": "You back up claims with concrete numbers and specific outcomes.",
        "weak_label": "Show more impact",
        "weak_diagnosis": "You describe responsibilities more than concrete outcomes.",
        "weak_tip": "Use the STAR method and always finish with a specific result (e.g., 'reduced latency by 40%').",
        "recruiter_strength": "Backs claims with measurable outcomes",
        "recruiter_concern": "Tends to describe tasks more than measurable impact.",
    },
    "overall_credibility": {
        "strength_label": "High credibility",
        "strength_desc": "Your overall presentation is convincing and well-supported.",
        "weak_label": "Build credibility",
        "weak_diagnosis": "Your overall profile would benefit from more specific evidence.",
        "weak_tip": "Prepare 3-4 strong stories with measurable outcomes you can reference throughout conversations.",
        "recruiter_strength": "Highly credible overall presentation",
        "recruiter_concern": "Overall profile would benefit from stronger evidence.",
    },
}

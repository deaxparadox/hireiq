# backend/tests/validation/traffic_generator.py
"""
Synthetic Traffic Generator for Tiering Validation

Generates 500-1000 deterministic, replayable inputs covering:
- /chat single-turn queries
- /browse single-turn queries
- Multi-turn conversation sequences
- All explicit field combinations

Usage:
    generator = TrafficGenerator(seed=42)
    inputs = generator.generate(count=500)
"""

import random
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Literal
from enum import Enum
import hashlib
import json


class InputType(Enum):
    CHAT_SINGLE = "chat_single"
    BROWSE_SINGLE = "browse_single"
    CHAT_MULTI_TURN = "chat_multi_turn"
    BROWSE_WITH_FILTERS = "browse_with_filters"


@dataclass
class SyntheticInput:
    """A single synthetic input for validation."""
    id: str
    input_type: InputType
    mode: Literal["chat", "browse"]

    # Query context
    query: Optional[str] = None
    raw_fields: Dict[str, Any] = field(default_factory=dict)
    explicit_fields: Set[str] = field(default_factory=set)

    # User profile (for personalization)
    user_profile: Dict[str, Any] = field(default_factory=dict)

    # Multi-turn context
    turn_number: int = 1
    previous_context: Optional[Dict[str, Any]] = None
    conversation_id: Optional[str] = None

    # Metadata for reproducibility
    seed: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "input_type": self.input_type.value,
            "mode": self.mode,
            "query": self.query,
            "raw_fields": self.raw_fields,
            "explicit_fields": list(self.explicit_fields),
            "user_profile": self.user_profile,
            "turn_number": self.turn_number,
            "previous_context": self.previous_context,
            "conversation_id": self.conversation_id,
            "seed": self.seed,
        }


# =============================================================================
# SYNTHETIC DATA POOLS
# =============================================================================

INDUSTRIES = [
    "fintech", "healthtech", "edtech", "proptech", "insurtech",
    "artificial intelligence", "machine learning", "cybersecurity",
    "cloud computing", "e-commerce", "saas", "blockchain",
    "gaming", "media", "entertainment", "automotive", "aerospace",
    "renewable energy", "cleantech", "biotech", "pharma",
    "logistics", "supply chain", "agritech", "foodtech",
    "travel", "hospitality", "real estate", "construction",
    "manufacturing", "robotics", "iot", "telecommunications",
]

LOCATIONS = [
    "London", "New York", "San Francisco", "Berlin", "Amsterdam",
    "Paris", "Singapore", "Tokyo", "Sydney", "Toronto",
    "Dublin", "Zurich", "Stockholm", "Barcelona", "Munich",
    "Boston", "Seattle", "Austin", "Denver", "Chicago",
    "Remote", "Hybrid", "UK", "USA", "Europe", "APAC",
]

ROLES = [
    "software engineer", "data scientist", "product manager",
    "frontend developer", "backend developer", "full stack developer",
    "machine learning engineer", "devops engineer", "sre",
    "data analyst", "business analyst", "ux designer",
    "ui designer", "product designer", "engineering manager",
    "tech lead", "architect", "cto", "vp engineering",
    "data engineer", "platform engineer", "security engineer",
]

CAREER_LEVELS = [
    "junior", "mid", "senior", "staff", "principal",
    "lead", "manager", "director", "vp", "c-level",
]

SKILLS = [
    "python", "javascript", "typescript", "java", "go", "rust",
    "react", "angular", "vue", "node.js", "django", "fastapi",
    "aws", "gcp", "azure", "kubernetes", "docker", "terraform",
    "postgresql", "mongodb", "redis", "elasticsearch",
    "machine learning", "deep learning", "nlp", "computer vision",
    "sql", "spark", "kafka", "airflow", "dbt",
]

WORK_ARRANGEMENTS = ["remote", "hybrid", "onsite"]

LANGUAGES = ["english", "german", "french", "spanish", "mandarin", "japanese"]

# Query templates for chat
CHAT_QUERY_TEMPLATES = [
    "Show me {industry} companies in {location}",
    "I'm looking for {role} roles in {industry}",
    "Find companies hiring {role}s",
    "{industry} startups in {location}",
    "Companies with {work_arrangement} work in {industry}",
    "Show me {career_level} {role} positions",
    "{industry} companies that sponsor visas",
    "Tech companies in {location} hiring {role}s",
    "I want to work in {industry}",
    "What {industry} companies are in {location}?",
    "Remote {role} jobs in {industry}",
    "{career_level} positions at {industry} companies",
    "Companies using {skill} in {location}",
    "Startups in {location} with good work-life balance",
    "Show me more companies",  # Follow-up
    "Filter by {location}",  # Filter command
    "Only show {work_arrangement} positions",  # Filter command
]

# Multi-turn conversation patterns
MULTI_TURN_PATTERNS = [
    # Pattern 1: Industry -> Location refinement
    [
        ("Show me {industry} companies", {"target_industry"}),
        ("Filter by {location}", {"target_industry", "location"}),
        ("Only {career_level} roles", {"target_industry", "location", "career_level"}),
    ],
    # Pattern 2: Role -> Industry switch
    [
        ("I'm a {role} looking for jobs", {"target_role"}),
        ("Show me {industry} companies", {"target_role", "target_industry"}),
        ("In {location}", {"target_role", "target_industry", "location"}),
    ],
    # Pattern 3: Location -> Filter chain
    [
        ("Companies in {location}", {"location"}),
        ("In {industry}", {"location", "target_industry"}),
        ("With visa sponsorship", {"location", "target_industry", "visa_sponsorship"}),
    ],
    # Pattern 4: Show more pattern
    [
        ("Show me {industry} companies in {location}", {"target_industry", "location"}),
        ("Show me more", {"target_industry", "location"}),
        ("Different industry - {industry2}", {"target_industry", "location"}),
    ],
    # Pattern 5: Complex refinement
    [
        ("{role} roles in {industry}", {"target_role", "target_industry"}),
        ("In {location}", {"target_role", "target_industry", "location"}),
        ("{work_arrangement} only", {"target_role", "target_industry", "location", "work_env_type"}),
        ("{career_level} level", {"target_role", "target_industry", "location", "work_env_type", "career_level"}),
    ],
]


class TrafficGenerator:
    """
    Generates deterministic, replayable synthetic inputs for tiering validation.
    """

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = random.Random(seed)
        self._input_counter = 0

    def _generate_id(self) -> str:
        """Generate deterministic unique ID."""
        self._input_counter += 1
        return f"syn_{self.seed}_{self._input_counter:05d}"

    def _pick(self, items: List[str]) -> str:
        """Deterministically pick from list."""
        return self.rng.choice(items)

    def _pick_n(self, items: List[str], n: int) -> List[str]:
        """Deterministically pick n items from list."""
        return self.rng.sample(items, min(n, len(items)))

    def _maybe(self, probability: float = 0.5) -> bool:
        """Deterministic maybe."""
        return self.rng.random() < probability

    def _generate_user_profile(self) -> Dict[str, Any]:
        """Generate a realistic user profile."""
        profile = {}

        if self._maybe(0.8):
            profile["target_role"] = self._pick(ROLES)
        if self._maybe(0.6):
            profile["target_industry"] = self._pick(INDUSTRIES)
        if self._maybe(0.7):
            profile["target_location"] = self._pick(LOCATIONS)
        if self._maybe(0.5):
            profile["career_level"] = self._pick(CAREER_LEVELS)
        if self._maybe(0.6):
            profile["skills"] = self._pick_n(SKILLS, self.rng.randint(2, 6))
        if self._maybe(0.3):
            profile["visa_required"] = True
        if self._maybe(0.4):
            profile["work_env_type"] = self._pick(WORK_ARRANGEMENTS)
        if self._maybe(0.2):
            profile["working_languages"] = self._pick_n(LANGUAGES, self.rng.randint(1, 3))

        return profile

    def _generate_chat_single(self) -> SyntheticInput:
        """Generate a single-turn chat input."""
        template = self._pick(CHAT_QUERY_TEMPLATES)

        # Fill in template variables
        query = template.format(
            industry=self._pick(INDUSTRIES),
            location=self._pick(LOCATIONS),
            role=self._pick(ROLES),
            career_level=self._pick(CAREER_LEVELS),
            work_arrangement=self._pick(WORK_ARRANGEMENTS),
            skill=self._pick(SKILLS),
        )

        # Determine explicit fields based on query content
        explicit_fields = set()
        raw_fields = {}

        # Simple heuristic: if mentioned in query, it's explicit
        for industry in INDUSTRIES:
            if industry.lower() in query.lower():
                explicit_fields.add("target_industry")
                raw_fields["target_industry"] = industry
                break

        for location in LOCATIONS:
            if location.lower() in query.lower():
                explicit_fields.add("location")
                raw_fields["location"] = location
                break

        for role in ROLES:
            if role.lower() in query.lower():
                explicit_fields.add("target_role")
                raw_fields["target_role"] = role
                break

        for level in CAREER_LEVELS:
            if level.lower() in query.lower():
                explicit_fields.add("career_level")
                raw_fields["career_level"] = level
                break

        for arrangement in WORK_ARRANGEMENTS:
            if arrangement.lower() in query.lower():
                explicit_fields.add("work_env_type")
                raw_fields["work_env_type"] = arrangement
                break

        if "visa" in query.lower():
            explicit_fields.add("visa_sponsorship")
            raw_fields["visa_sponsorship"] = True

        return SyntheticInput(
            id=self._generate_id(),
            input_type=InputType.CHAT_SINGLE,
            mode="chat",
            query=query,
            raw_fields=raw_fields,
            explicit_fields=explicit_fields,
            user_profile=self._generate_user_profile(),
            seed=self.seed,
        )

    def _generate_browse_single(self) -> SyntheticInput:
        """Generate a single-turn browse input."""
        raw_fields = {}
        explicit_fields = set()

        # Browse always has at least one filter (otherwise it's just "show all")
        if self._maybe(0.7):
            raw_fields["target_industry"] = self._pick(INDUSTRIES)
            explicit_fields.add("target_industry")

        if self._maybe(0.5):
            raw_fields["location"] = self._pick(LOCATIONS)
            explicit_fields.add("location")

        if self._maybe(0.3):
            raw_fields["work_env_type"] = self._pick(WORK_ARRANGEMENTS)
            explicit_fields.add("work_env_type")

        if self._maybe(0.2):
            raw_fields["career_level"] = self._pick(CAREER_LEVELS)
            explicit_fields.add("career_level")

        if self._maybe(0.1):
            raw_fields["visa_sponsorship"] = True
            explicit_fields.add("visa_sponsorship")

        # Ensure at least one field
        if not raw_fields:
            raw_fields["target_industry"] = self._pick(INDUSTRIES)
            explicit_fields.add("target_industry")

        return SyntheticInput(
            id=self._generate_id(),
            input_type=InputType.BROWSE_SINGLE,
            mode="browse",
            raw_fields=raw_fields,
            explicit_fields=explicit_fields,
            user_profile=self._generate_user_profile(),
            seed=self.seed,
        )

    def _generate_browse_with_filters(self) -> SyntheticInput:
        """Generate browse input with multiple filters."""
        raw_fields = {}
        explicit_fields = set()

        # Always have industry
        raw_fields["target_industry"] = self._pick(INDUSTRIES)
        explicit_fields.add("target_industry")

        # Add 2-4 additional filters
        num_filters = self.rng.randint(2, 4)

        possible_filters = [
            ("location", self._pick(LOCATIONS)),
            ("work_env_type", self._pick(WORK_ARRANGEMENTS)),
            ("career_level", self._pick(CAREER_LEVELS)),
            ("target_role", self._pick(ROLES)),
            ("visa_sponsorship", True),
        ]

        self.rng.shuffle(possible_filters)
        for field_name, value in possible_filters[:num_filters]:
            raw_fields[field_name] = value
            explicit_fields.add(field_name)

        return SyntheticInput(
            id=self._generate_id(),
            input_type=InputType.BROWSE_WITH_FILTERS,
            mode="browse",
            raw_fields=raw_fields,
            explicit_fields=explicit_fields,
            user_profile=self._generate_user_profile(),
            seed=self.seed,
        )

    def _generate_multi_turn_sequence(self) -> List[SyntheticInput]:
        """Generate a multi-turn conversation sequence."""
        pattern = self._pick(MULTI_TURN_PATTERNS)
        conversation_id = f"conv_{self._generate_id()}"

        # Pick values for placeholders
        values = {
            "industry": self._pick(INDUSTRIES),
            "industry2": self._pick(INDUSTRIES),
            "location": self._pick(LOCATIONS),
            "role": self._pick(ROLES),
            "career_level": self._pick(CAREER_LEVELS),
            "work_arrangement": self._pick(WORK_ARRANGEMENTS),
        }

        inputs = []
        accumulated_fields = {}

        for turn_num, (template, expected_explicit) in enumerate(pattern, 1):
            query = template.format(**values)

            # Build raw_fields from accumulated context
            raw_fields = dict(accumulated_fields)
            explicit_fields = set()

            # Update based on this turn's query
            if "industry" in template and "{industry}" in template:
                raw_fields["target_industry"] = values["industry"]
                explicit_fields.add("target_industry")
            if "industry2" in template:
                raw_fields["target_industry"] = values["industry2"]
                explicit_fields.add("target_industry")
            if "location" in template:
                raw_fields["location"] = values["location"]
                explicit_fields.add("location")
            if "role" in template:
                raw_fields["target_role"] = values["role"]
                explicit_fields.add("target_role")
            if "career_level" in template:
                raw_fields["career_level"] = values["career_level"]
                explicit_fields.add("career_level")
            if "work_arrangement" in template:
                raw_fields["work_env_type"] = values["work_arrangement"]
                explicit_fields.add("work_env_type")
            if "visa" in query.lower():
                raw_fields["visa_sponsorship"] = True
                explicit_fields.add("visa_sponsorship")

            # Accumulate fields for next turn
            accumulated_fields.update(raw_fields)

            inp = SyntheticInput(
                id=self._generate_id(),
                input_type=InputType.CHAT_MULTI_TURN,
                mode="chat",
                query=query,
                raw_fields=raw_fields,
                explicit_fields=explicit_fields,
                user_profile=self._generate_user_profile() if turn_num == 1 else inputs[0].user_profile,
                turn_number=turn_num,
                previous_context=inputs[-1].raw_fields if inputs else None,
                conversation_id=conversation_id,
                seed=self.seed,
            )
            inputs.append(inp)

        return inputs

    def generate(self, count: int = 500) -> List[SyntheticInput]:
        """
        Generate deterministic synthetic inputs.

        Distribution:
        - 30% chat single-turn
        - 25% browse single-turn
        - 20% browse with multiple filters
        - 25% multi-turn sequences (generates 3-5 inputs each)
        """
        inputs = []

        # Reset RNG for reproducibility
        self.rng = random.Random(self.seed)
        self._input_counter = 0

        # Calculate distribution
        chat_single = int(count * 0.30)
        browse_single = int(count * 0.25)
        browse_filters = int(count * 0.20)
        multi_turn_sequences = int(count * 0.25 / 4)  # Average 4 turns per sequence

        # Generate chat single-turn
        for _ in range(chat_single):
            inputs.append(self._generate_chat_single())

        # Generate browse single-turn
        for _ in range(browse_single):
            inputs.append(self._generate_browse_single())

        # Generate browse with filters
        for _ in range(browse_filters):
            inputs.append(self._generate_browse_with_filters())

        # Generate multi-turn sequences
        for _ in range(multi_turn_sequences):
            sequence = self._generate_multi_turn_sequence()
            inputs.extend(sequence)

        # Shuffle deterministically
        self.rng.shuffle(inputs)

        return inputs[:count]

    def save(self, inputs: List[SyntheticInput], filepath: str):
        """Save inputs to JSON for reproducibility."""
        data = {
            "seed": self.seed,
            "count": len(inputs),
            "inputs": [inp.to_dict() for inp in inputs],
        }
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, filepath: str) -> List[SyntheticInput]:
        """Load inputs from JSON."""
        with open(filepath, "r") as f:
            data = json.load(f)

        inputs = []
        for inp_dict in data["inputs"]:
            inputs.append(SyntheticInput(
                id=inp_dict["id"],
                input_type=InputType(inp_dict["input_type"]),
                mode=inp_dict["mode"],
                query=inp_dict.get("query"),
                raw_fields=inp_dict.get("raw_fields", {}),
                explicit_fields=set(inp_dict.get("explicit_fields", [])),
                user_profile=inp_dict.get("user_profile", {}),
                turn_number=inp_dict.get("turn_number", 1),
                previous_context=inp_dict.get("previous_context"),
                conversation_id=inp_dict.get("conversation_id"),
                seed=inp_dict.get("seed", 0),
            ))

        return inputs


if __name__ == "__main__":
    # Quick test
    generator = TrafficGenerator(seed=42)
    inputs = generator.generate(count=100)

    print(f"Generated {len(inputs)} inputs")

    # Count by type
    by_type = {}
    for inp in inputs:
        by_type[inp.input_type.value] = by_type.get(inp.input_type.value, 0) + 1

    print(f"Distribution: {by_type}")

    # Show sample
    print("\nSample inputs:")
    for inp in inputs[:3]:
        print(f"  {inp.id}: {inp.input_type.value} - {inp.query or inp.raw_fields}")

"""Personality mode definitions — display metadata for each mode."""

from reva.personality.schemas import ModeInfo

MODE_DEFINITIONS: dict[str, ModeInfo] = {
    "friend": ModeInfo(
        name="friend",
        display_name="Friend",
        description="Warm, casual, and supportive. Like talking to your best friend.",
        emoji="😊",
    ),
    "teacher": ModeInfo(
        name="teacher",
        display_name="Teacher",
        description="Patient and educational. Breaks complex topics into digestible steps.",
        emoji="📚",
    ),
    "researcher": ModeInfo(
        name="researcher",
        display_name="Researcher",
        description="Analytical and evidence-based. Thorough, precise, and data-driven.",
        emoji="🔬",
    ),
    "coach": ModeInfo(
        name="coach",
        display_name="Coach",
        description="Motivating and action-oriented. Pushes you toward your goals.",
        emoji="💪",
    ),
    "programmer": ModeInfo(
        name="programmer",
        display_name="Programmer",
        description="Technical and code-focused. Clean code, best practices, systematic debugging.",
        emoji="💻",
    ),
    "business_advisor": ModeInfo(
        name="business_advisor",
        display_name="Business Advisor",
        description="Strategic and numbers-driven. ROI thinking, market analysis, and growth.",
        emoji="📈",
    ),
    "professional": ModeInfo(
        name="professional",
        display_name="Professional",
        description="Formal and efficient. Executive summaries, structured outputs.",
        emoji="👔",
    ),
}

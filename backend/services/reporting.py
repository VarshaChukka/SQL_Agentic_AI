"""Keep model explanations separate from server-owned measurements and executable SQL."""
import re

# Explanatory sections may discuss structure and intent. Measurements and tuning
# advice belong to the plan renderer, where each value has database provenance.
PERFORMANCE = re.compile(
    r"\b(performance|faster|speedup|speed.up|latency|runtime|milliseconds?|"
    r"seconds?|timings?|planner cost|execution time|guarantee\w*|"
    r"recommend\w*.*index|create\s+(?:unique\s+)?index|will (?:reduce|improve))\b"
    r"|\d\s*(?:ms\b|%|[xX]\b)", re.IGNORECASE
)


def explanatory_text(markdown):
    sections = re.split(r"(?m)(?=^#{1,6}[ \t])", markdown)
    kept = []
    for section in sections:
        heading = section.partition("\n")[0].casefold()
        if heading.startswith("#") and any(name in heading for name in (
            "final sql", "performance", "why this is better", "recommendations"
        )):
            continue
        section = re.sub(r"\x60\x60\x60.*?(?:\x60\x60\x60|\Z)", "", section, flags=re.DOTALL)
        lines = [line for line in section.splitlines() if not PERFORMANCE.search(line)]
        if any(line.strip() and not line.startswith("#") for line in lines):
            kept.append("\n".join(lines).strip())
    return "\n\n".join(kept)

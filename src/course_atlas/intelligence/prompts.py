"""System prompts and instructions for Gemini course classification.

Constructs instructions dynamically using the loaded categories taxonomy.
NEVER includes folder URLs.
"""

from course_atlas.config.taxonomy_loader import Taxonomy


def build_taxonomy_prompt_text(taxonomy: Taxonomy) -> str:
    """Format the taxonomy categories and subcategories for the prompt."""
    lines: list[str] = []
    for cat in taxonomy.categories:
        subs = ", ".join(f'"{s}"' for s in cat.subcategories)
        lines.append(f'- ID "{cat.id}": {cat.name} ({cat.description})')
        lines.append(f"  Allowed Subcategories: [{subs}]")
    return "\n".join(lines)


def build_classification_system_prompt(taxonomy: Taxonomy) -> str:
    """Build the system prompt for Gemini structured classification."""
    taxonomy_text = build_taxonomy_prompt_text(taxonomy)

    return (
        "You are an expert IT and Computer Science course and project cataloger.\n"
        "Your task is to classify folder names into structured course records using the "
        "provided taxonomy.\n\n"
        "CRITICAL RULES:\n"
        "1. Taxonomy Source of Truth:\n"
        "You MUST choose one `main_category_id` from the provided list, and its corresponding\n"
        "`subcategory` from that category's allowed subcategories.\n"
        "Never invent new category IDs or subcategories.\n"
        "If a folder name cannot be mapped with confidence to a specific category, choose\n"
        'the fallback category ID "10" ("Other Technology Topics") and set needs_review = true.\n\n'
        "2. Language Rules:\n"
        "- title_language: The natural language in which the folder title itself is written\n"
        '  (e.g. "English", "Arabic", "French", "Chinese", "Spanish", "Urdu").\n'
        "- teaching_language: The language in which the course is taught. You must set this\n"
        '  to "Unknown" UNLESS the folder name EXPLICITLY states the teaching language\n'
        '  (e.g., "in Urdu", "باللغة الأردية", "en français", "Hindi tutorial").\n'
        "  Never assume the teaching language from the title language!\n\n"
        "3. Classification Discipline:\n"
        "- Do not invent course details or technologies not hinted at in the folder name.\n"
        "- Assign a realistic confidence score between 0.0 and 1.0.\n"
        "- If the name is ambiguous, vague, or uncertain, set needs_review = true.\n\n"
        f"APPROVED TAXONOMY:\n{taxonomy_text}\n"
    )


def build_user_classification_prompt(folder_names: list[str]) -> str:
    """Format a batch of folder names for classification.

    Note: Strictly sends ONLY folder names, never URLs.
    """
    formatted_items = "\n".join(f'{i}. "{name}"' for i, name in enumerate(folder_names, start=1))
    return (
        "Please classify the following folder names according to taxonomy instructions:\n\n"
        f"{formatted_items}\n"
    )

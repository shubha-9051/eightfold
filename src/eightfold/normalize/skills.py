"""Skill canonicalization.

A small, deterministic synonym dictionary maps common aliases to a canonical
skill name. Unknown skills fall back to a tidy title-cased form. The point is
consistency: ``js``, ``JS`` and ``javascript`` must all collapse to one name so
they merge and dedupe correctly across sources.
"""

from __future__ import annotations

# alias (lowercased, stripped) -> canonical name
_SYNONYMS: dict[str, str] = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "python3": "Python",
    "golang": "Go",
    "go": "Go",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "express": "Express.js",
    "expressjs": "Express.js",
    "express.js": "Express.js",
    "next": "Next.js",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "next js": "Next.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "psql": "PostgreSQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "mysql": "MySQL",
    "nosql": "NoSQL",
    "git": "Git",
    "github": "GitHub",
    "postman": "Postman",
    "vs code": "VS Code",
    "vscode": "VS Code",
    "linux": "Linux",
    "rest api": "REST API",
    "rest apis": "REST API",
    "restful apis": "REST API",
    "api integration": "API Integration",
    "jwt": "JWT",
    "jwt authentication": "JWT",
    "oops": "OOP",
    "oop": "OOP",
    "dbms": "DBMS",
    "data structures & algorithms": "Data Structures & Algorithms",
    "dsa": "Data Structures & Algorithms",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "tf": "Terraform",
    "terraform": "Terraform",
    "aws": "AWS",
    "gcp": "GCP",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "nlp": "NLP",
    "pytorch": "PyTorch",
    "torch": "PyTorch",
    "tensorflow": "TensorFlow",
    "pandas": "pandas",
    "numpy": "NumPy",
    "sql": "SQL",
    "html": "HTML",
    "css": "CSS",
    "rest": "REST",
    "graphql": "GraphQL",
    "docker": "Docker",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "java": "Java",
    "rust": "Rust",
    "scala": "Scala",
    "kotlin": "Kotlin",
    "swift": "Swift",
}


def canonicalize_skill(raw: str) -> str | None:
    """Map a raw skill string to its canonical name, or ``None`` if empty."""
    if raw is None:
        return None
    key = raw.strip().lower()
    if not key:
        return None
    if key in _SYNONYMS:
        return _SYNONYMS[key]
    # Fall back to a tidy form: preserve known acronym casing else title-case.
    cleaned = raw.strip()
    if cleaned.isupper() and len(cleaned) <= 5:
        return cleaned  # likely an acronym the user already cased (e.g. "SAP")
    return cleaned.title()


def canonicalize_skills(raws: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for raw in raws:
        name = canonicalize_skill(raw)
        if name and name not in seen:
            seen[name] = None
    return list(seen.keys())

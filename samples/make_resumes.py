"""Generate the sample resume fixtures (PDF / DOCX / TXT).

Run once to (re)create files under ``samples/resumes/``::

    uv run python samples/make_resumes.py

The content is deliberately varied to exercise the pipeline:
* Jane Doe — PDF; appears in the CSV too but with a CONFLICTING current employer
  (CSV: Acme Corp / Senior SW Eng; resume: Globex Industries / Staff Eng).
* John Smith — DOCX; "Title at Company | dates" shape.
* Maria Garcia — PDF; CSV row is sparse (no phone/company), resume fills it in.
* Alex Turner — TXT; resume-only candidate, absent from the CSV.
"""

from __future__ import annotations

from pathlib import Path

RESUMES = Path(__file__).parent / "resumes"

JANE = """Jane Doe
San Francisco, CA
jane.doe@example.com | +1 415-555-0182 | linkedin.com/in/janedoe | github.com/janedoe

Summary
Staff Software Engineer with 8 years building distributed payment systems.
Passionate about reliability and developer experience.

Experience
Staff Software Engineer, Globex Industries (Jan 2022 - Present)
Led migration to a microservices architecture serving 10M users.
Senior Software Engineer, Acme Corp (Jun 2018 - Dec 2021)
Built the core billing platform in Python and Go.

Education
B.S. in Computer Science, Stanford University, 2016

Skills
Python, Go, Kubernetes, PostgreSQL, React, AWS, GraphQL
"""

JOHN = """John Smith
London, United Kingdom
john.smith@example.com | +44 20 7946 0958

Objective
Engineering leader focused on growing high-performing platform teams.

Work Experience
Engineering Manager at Globex Ltd | Mar 2020 - Present
Manage three backend squads.
Senior Backend Engineer at Hooli | Jan 2016 - Dec 2020
Owned the search infrastructure.

Education
M.S. in Software Engineering, University of Oxford, 2014

Skills
Java, Kotlin, Kubernetes, Terraform, SQL
"""

MARIA = """Maria Garcia
maria.garcia@example.com | +1 (212) 555-0147

Profile
Data Scientist specializing in NLP and recommendation systems.

Experience
Data Scientist, Initrode (Aug 2019 - Present)
Built ML pipelines for churn prediction.

Education
Ph.D. in Statistics, MIT, 2019

Skills
Python, Machine Learning, NLP, SQL, PyTorch, Pandas
"""

ALEX = """Alex Turner
Berlin, Germany
alex.turner@example.com | +49 30 901820

Summary
Frontend engineer who loves design systems and accessibility.

Experience
Frontend Engineer, Umbrella GmbH (Feb 2021 - Present)
Shipped the company-wide component library.

Education
B.A. in Design, Technical University of Berlin, 2018

Skills
JavaScript, TypeScript, React, CSS, HTML
"""


def write_pdf(text: str, path: Path) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    width, height = letter
    y = height - 72
    for line in text.splitlines():
        c.drawString(72, y, line)
        y -= 14
        if y < 72:
            c.showPage()
            y = height - 72
    c.save()


def write_docx(text: str, path: Path) -> None:
    import docx

    document = docx.Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(str(path))


def main() -> None:
    RESUMES.mkdir(parents=True, exist_ok=True)
    write_pdf(JANE, RESUMES / "jane_doe.pdf")
    write_docx(JOHN, RESUMES / "john_smith.docx")
    write_pdf(MARIA, RESUMES / "maria_garcia.pdf")
    (RESUMES / "alex_turner.txt").write_text(ALEX, encoding="utf-8")
    print(f"wrote 4 resumes -> {RESUMES}")


if __name__ == "__main__":
    main()

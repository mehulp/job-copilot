def cv_to_text(cv:dict) -> str:
    """Flatten a CV dictionary into one block of text for keyword matching."""
    parts = [cv.get("headline", ""), cv.get("summary", "")]
    parts.extend(cv.get("skills", []))
    parts.extend(cv.get("certifications", []))
    for job in cv.get("experience", []):
        parts.append(job.get("title", ""))
        parts.append(job.get("company", ""))
        parts.extend(job.get("bullets", []))
    return "\n".join(filter(None, parts))

def cv_evidence(cv: dict) -> list[str]:
    """Return the CV's experience bullets as a list of separate lines."""
    # TODO 11: collect every bullet from every job in cv["experience"] into one flat list
    #   Hint 1: a list comprehension with two for clauses: first over the jobs, then over each job's bullets.
    return [
        bullet
        for job in cv.get("experience", [])
        for bullet in job.get("bullets", [])
    ]
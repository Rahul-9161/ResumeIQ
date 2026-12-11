"""
Skill gap analysis — compares candidate resume skills against job requirements.

Design decisions
----------------
Case-insensitive comparison
    All skill strings are stripped and lowercased for matching, but the
    *original casing* from the source list is preserved in the output.
    "Python", "python" and "PYTHON" all match; the job's casing is used for
    the returned 'matching' and 'missing' lists (job is the reference).
    The resume's casing is used for 'additional'.

This matters for technical terms like C#, .NET, R, Go, AWS whose uppercase
characters carry meaning and must not be silently changed in API responses.

match_rate denominator
    match_rate = matched / len(job_required)
    It measures how well the candidate covers the job requirements.
    If job_required_skills is empty (parsing failed or not provided), the
    rate is 0.0 — NOT 1.0 — to avoid inflating the overall analysis score
    when requirement data is unavailable.

Output ordering
    All three lists are sorted for deterministic, testable output.
"""

import logging
from typing import List

from app.schemas.analyze import SkillGapDetail

logger = logging.getLogger(__name__)


class SkillGapAnalyzer:
    """
    Analyses the gap between a candidate's extracted skills and job requirements.

    All public methods are static — no instance state is needed.
    """

    @staticmethod
    def analyze(
        resume_skills: List[str],
        job_required_skills: List[str],
    ) -> SkillGapDetail:
        """
        Compare resume skills against job requirements.

        Parameters
        ----------
        resume_skills:
            Skills extracted from the candidate's resume. May be empty if
            resume parsing has not run yet.
        job_required_skills:
            Skills required by the job description. May be empty if job
            parsing has not run yet or the job has no explicit requirements.

        Returns
        -------
        SkillGapDetail
            - matching    : skills present in both resume and job (job casing)
            - missing     : job skills absent from the resume (job casing)
            - additional  : resume skills not required by the job (resume casing)
            - match_rate  : float in [0.0, 1.0] — fraction of job skills covered

        Edge cases
        ----------
        - Both lists empty      → all lists empty, match_rate = 0.0
        - job_required empty    → all resume skills go to 'additional', rate = 0.0
        - resume_skills empty   → all job skills go to 'missing', rate = 0.0
        - Duplicate skills      → deduplicated before comparison
        """
        # Build case-insensitive lookup maps: lowercase_key -> original_string
        # If a skill appears multiple times, the last occurrence wins (duplicates discarded).
        resume_map: dict[str, str] = {
            s.strip().lower(): s.strip()
            for s in resume_skills
            if s.strip()
        }
        job_map: dict[str, str] = {
            s.strip().lower(): s.strip()
            for s in job_required_skills
            if s.strip()
        }

        resume_keys = set(resume_map.keys())
        job_keys = set(job_map.keys())

        if not job_keys:
            logger.warning(
                "job_required_skills is empty — match_rate forced to 0.0. "
                "Ensure job description was parsed before triggering analysis."
            )
            return SkillGapDetail(
                matching=[],
                missing=[],
                additional=sorted(resume_map[k] for k in resume_keys),
                match_rate=0.0,
            )

        matched_keys = resume_keys & job_keys
        missing_keys = job_keys - resume_keys
        additional_keys = resume_keys - job_keys

        match_rate = round(len(matched_keys) / len(job_keys), 4)

        # Restore original casing for output:
        #   matched/missing → job casing (job is the authoritative reference)
        #   additional      → resume casing (candidate's own representation)
        matching = sorted(job_map[k] for k in matched_keys)
        missing = sorted(job_map[k] for k in missing_keys)
        additional = sorted(resume_map[k] for k in additional_keys)

        logger.info(
            "Skill gap analysis complete — matched: %d, missing: %d, "
            "additional: %d, match_rate: %.4f",
            len(matching), len(missing), len(additional), match_rate,
        )

        return SkillGapDetail(
            matching=matching,
            missing=missing,
            additional=additional,
            match_rate=match_rate,
        )


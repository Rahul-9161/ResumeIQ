"""
Grounded recommendation generator for ResumeIQ analysis results.

Design principle
----------------
Recommendations MUST NEVER fabricate candidate experience, degrees, or past
roles.  Every recommendation is derived strictly from observed gaps between
the extracted resume data and the parsed job requirements.
"""

import logging

from app.schemas.analyze import AtsScoreDetail, PreferredSkillsDetail, SkillGapDetail
from app.schemas.parse import JobParseResponse, ResumeParseResponse
from app.services.ats_scorer import SECTION_HEADERS, AtsScorer

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """Generates factual, actionable resume improvement recommendations."""

    @staticmethod
    def generate(
        resume: ResumeParseResponse,
        job: JobParseResponse,
        ats_score: AtsScoreDetail,
        semantic_score: float,
        skill_gap: SkillGapDetail,
        preferred_skills: PreferredSkillsDetail,
        job_text: str = "",
    ) -> list[str]:
        """Produce prioritized improvement suggestions from actual score signals."""
        recommendations: list[str] = []

        # 1. Missing required skills
        if skill_gap.missing:
            top_missing = ", ".join(skill_gap.missing[:5])
            suffix = (
                f" (and {len(skill_gap.missing) - 5} more)"
                if len(skill_gap.missing) > 5
                else ""
            )
            recommendations.append(
                f"Address missing required skills by highlighting verified project or work "
                f"experience with: {top_missing}{suffix}."
            )

        # 2. Missing preferred skills
        if preferred_skills.missing:
            top_pref = ", ".join(preferred_skills.missing[:4])
            recommendations.append(
                f"Consider showcasing familiarity or coursework in preferred skills to stand out: "
                f"{top_pref}."
            )

        # 3. ATS keyword coverage
        if ats_score.keyword_match < 60:
            already_highlighted = set(skill_gap.missing[:5]) | set(
                preferred_skills.missing[:4]
            )
            missing_keywords = (
                AtsScorer.missing_technical_keywords(
                    resume.raw_text,
                    job_text,
                    exclude=already_highlighted,
                    limit=5,
                )
                if job_text.strip()
                else []
            )
            if missing_keywords:
                recommendations.append(
                    f"Keyword match is {ats_score.keyword_match}%. Where applicable to your "
                    f"verified background, consider incorporating relevant JD terms such as: "
                    f"{', '.join(missing_keywords)}."
                )
            else:
                recommendations.append(
                    f"Keyword match is {ats_score.keyword_match}%. Align resume wording with exact "
                    f"technical and domain terms from the job description."
                )

        # 4. Formatting & ATS readability
        if ats_score.format_score < 60:
            recommendations.append(
                f"Formatting score is {ats_score.format_score}%. Structure achievements using "
                f"concise bullet points (at least 5–10 bullets across sections) for better ATS readability."
            )

        # 5. Missing standard resume sections
        if ats_score.section_score < 80:
            detected_sections = AtsScorer.detected_standard_sections(resume.raw_text)
            missing_sections = [
                h.title() for h in SECTION_HEADERS if h not in detected_sections
            ]
            if missing_sections:
                recommendations.append(
                    f"Consider adding clear section headings for missing standard sections: "
                    f"{', '.join(missing_sections)}."
                )

        # 6. Semantic relevance
        if semantic_score < 65.0:
            recommendations.append(
                f"Semantic similarity is {semantic_score:.1f}%. Tailor your summary and "
                f"experience bullet points to reflect the core responsibilities of this role."
            )

        # 7. Certifications requested in JD
        if job.certifications:
            resume_certs_lower = {c.lower() for c in resume.certifications}
            missing_certs = [
                c
                for c in job.certifications
                if not any(c.lower() in rc or rc in c.lower() for rc in resume_certs_lower)
            ]
            if missing_certs:
                recommendations.append(
                    f"Note that the job mentions certifications ({', '.join(missing_certs)}). "
                    f"Include any equivalent credentials you currently hold."
                )

        if not recommendations:
            recommendations.append(
                "Strong overall alignment across ATS keywords, section structure, and required "
                "technical skills. Quantify project impact metrics where available to strengthen further."
            )

        return recommendations

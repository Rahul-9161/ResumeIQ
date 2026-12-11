package com.resumeiq.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

/**
 * Typed Java representation of Python FastAPI {@code FullAnalysisResponse}
 * from {@code POST /api/v1/analyze/full}, preserving exact snake_case property names.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public record AiFullAnalysisResponse(
    @JsonProperty("overall_score") Integer overallScore,
    @JsonProperty("ats_score") AtsScoreDetail atsScore,
    @JsonProperty("semantic_score") Double semanticScore,
    @JsonProperty("skill_gap") SkillGapDetail skillGap,
    @JsonProperty("preferred_skills") PreferredSkillsDetail preferredSkills,
    @JsonProperty("resume") ResumeParseDetail resume,
    @JsonProperty("job") JobParseDetail job,
    @JsonProperty("recommendations") List<String> recommendations
) {
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AtsScoreDetail(
        @JsonProperty("total") Integer total,
        @JsonProperty("keyword_match") Integer keywordMatch,
        @JsonProperty("format_score") Integer formatScore,
        @JsonProperty("section_score") Integer sectionScore
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record SkillGapDetail(
        @JsonProperty("matching") List<String> matching,
        @JsonProperty("missing") List<String> missing,
        @JsonProperty("additional") List<String> additional,
        @JsonProperty("match_rate") Double matchRate
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record PreferredSkillsDetail(
        @JsonProperty("preferred_skills") List<String> preferredSkills,
        @JsonProperty("matching") List<String> matching,
        @JsonProperty("missing") List<String> missing
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record ResumeParseDetail(
        @JsonProperty("full_name") String fullName,
        @JsonProperty("email") String email,
        @JsonProperty("phone") String phone,
        @JsonProperty("summary") String summary,
        @JsonProperty("skills") List<String> skills,
        @JsonProperty("experience") List<ExperienceEntry> experience,
        @JsonProperty("education") List<EducationEntry> education,
        @JsonProperty("projects") List<ProjectEntry> projects,
        @JsonProperty("certifications") List<String> certifications,
        @JsonProperty("raw_text") String rawText
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record ExperienceEntry(
        @JsonProperty("title") String title,
        @JsonProperty("company") String company,
        @JsonProperty("start_date") String startDate,
        @JsonProperty("end_date") String endDate,
        @JsonProperty("description") String description
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record EducationEntry(
        @JsonProperty("degree") String degree,
        @JsonProperty("institution") String institution,
        @JsonProperty("year") String year
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record ProjectEntry(
        @JsonProperty("name") String name,
        @JsonProperty("description") String description,
        @JsonProperty("technologies") List<String> technologies,
        @JsonProperty("url") String url
    ) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record JobParseDetail(
        @JsonProperty("job_title") String jobTitle,
        @JsonProperty("required_skills") List<String> requiredSkills,
        @JsonProperty("preferred_skills") List<String> preferredSkills,
        @JsonProperty("certifications") List<String> certifications,
        @JsonProperty("experience_level") String experienceLevel,
        @JsonProperty("experience_years") Integer experienceYears,
        @JsonProperty("education_requirements") List<String> educationRequirements,
        @JsonProperty("employment_type") String employmentType
    ) {
    }
}

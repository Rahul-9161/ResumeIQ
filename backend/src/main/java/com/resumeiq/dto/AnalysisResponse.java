package com.resumeiq.dto;

import com.resumeiq.entity.Analysis;

import java.time.OffsetDateTime;
import java.util.Map;
import java.util.UUID;

/**
 * Full persisted ATS analysis response returned by {@code POST /api/v1/analyses}
 * and {@code GET /api/v1/analyses/{id}}.
 */
public record AnalysisResponse(
    UUID id,
    UUID resumeId,
    String resumeFileName,
    UUID jobDescriptionId,
    String jobTitle,
    int overallScore,
    int atsScore,
    double semanticScore,
    Map<String, Object> analysisResult,
    OffsetDateTime createdAt
) {
    public static AnalysisResponse from(Analysis analysis) {
        return new AnalysisResponse(
            analysis.getId(),
            analysis.getResume().getId(),
            analysis.getResume().getOriginalFileName(),
            analysis.getJobDescription().getId(),
            analysis.getJobDescription().getJobTitle(),
            analysis.getOverallScore(),
            analysis.getAtsScore(),
            analysis.getSemanticScore(),
            analysis.getAnalysisResult(),
            analysis.getCreatedAt()
        );
    }
}

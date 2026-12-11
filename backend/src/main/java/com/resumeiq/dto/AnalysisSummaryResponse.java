package com.resumeiq.dto;

import com.resumeiq.entity.Analysis;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Lightweight summary representation for {@code GET /api/v1/analyses} history listings.
 */
public record AnalysisSummaryResponse(
    UUID id,
    UUID resumeId,
    String resumeFileName,
    UUID jobDescriptionId,
    String jobTitle,
    int overallScore,
    int atsScore,
    double semanticScore,
    OffsetDateTime createdAt
) {
    public static AnalysisSummaryResponse from(Analysis analysis) {
        return new AnalysisSummaryResponse(
            analysis.getId(),
            analysis.getResume().getId(),
            analysis.getResume().getOriginalFileName(),
            analysis.getJobDescription().getId(),
            analysis.getJobDescription().getJobTitle(),
            analysis.getOverallScore(),
            analysis.getAtsScore(),
            analysis.getSemanticScore(),
            analysis.getCreatedAt()
        );
    }
}

package com.resumeiq.dto;

import jakarta.validation.constraints.NotNull;

import java.util.UUID;

/**
 * Payload for {@code POST /api/v1/analyses}.
 * Accepts only owned resource identifiers; scores and AI outputs are computed server-side.
 */
public record CreateAnalysisRequest(
    @NotNull(message = "Resume ID is required")
    UUID resumeId,

    @NotNull(message = "Job description ID is required")
    UUID jobDescriptionId
) {
}

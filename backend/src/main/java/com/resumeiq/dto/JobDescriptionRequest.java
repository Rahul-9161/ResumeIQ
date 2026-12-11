package com.resumeiq.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/**
 * Payload for creating or updating a job description.
 * Minimum 50 non-whitespace characters matches the Python AI service requirement.
 */
public record JobDescriptionRequest(
    @NotBlank(message = "Job title is required")
    @Size(min = 2, max = 255, message = "Job title must be between 2 and 255 characters")
    String jobTitle,

    @NotBlank(message = "Job description is required")
    @Size(min = 50, max = 50_000, message = "Job description must contain at least 50 characters")
    String description
) {
}

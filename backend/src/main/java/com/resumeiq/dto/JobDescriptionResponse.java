package com.resumeiq.dto;

import com.resumeiq.entity.JobDescription;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Job description representation returned to authenticated owners.
 */
public record JobDescriptionResponse(
    UUID id,
    String jobTitle,
    String description,
    OffsetDateTime createdAt,
    OffsetDateTime updatedAt
) {
    public static JobDescriptionResponse from(JobDescription job) {
        return new JobDescriptionResponse(
            job.getId(),
            job.getJobTitle(),
            job.getDescription(),
            job.getCreatedAt(),
            job.getUpdatedAt()
        );
    }
}

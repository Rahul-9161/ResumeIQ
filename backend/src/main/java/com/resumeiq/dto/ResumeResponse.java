package com.resumeiq.dto;

import com.resumeiq.entity.Resume;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Public resume metadata returned by Resume endpoints.
 * Intentionally omits internal storage paths.
 */
public record ResumeResponse(
    UUID id,
    String originalFileName,
    String fileType,
    long fileSize,
    OffsetDateTime uploadedAt
) {
    public static ResumeResponse from(Resume resume) {
        return new ResumeResponse(
            resume.getId(),
            resume.getOriginalFileName(),
            resume.getFileType(),
            resume.getFileSize(),
            resume.getUploadedAt()
        );
    }
}

package com.resumeiq.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;
import org.hibernate.type.SqlTypes;

import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

/**
 * Persisted FastAPI resume analysis result linked to a user, resume, and job description.
 * Stores summary scores as indexed/queryable columns alongside the full structured JSON payload
 * (mapped to PostgreSQL {@code jsonb} via Hibernate {@link SqlTypes#JSON}).
 */
@Entity
@Table(
    name = "analyses",
    indexes = {
        @Index(name = "idx_analyses_user_id", columnList = "user_id"),
        @Index(name = "idx_analyses_user_created", columnList = "user_id, created_at"),
        @Index(name = "idx_analyses_resume_id", columnList = "resume_id"),
        @Index(name = "idx_analyses_job_id", columnList = "job_description_id")
    }
)
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Analysis {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    @OnDelete(action = OnDeleteAction.CASCADE)
    private User user;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "resume_id", nullable = false)
    @OnDelete(action = OnDeleteAction.CASCADE)
    private Resume resume;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "job_description_id", nullable = false)
    @OnDelete(action = OnDeleteAction.CASCADE)
    private JobDescription jobDescription;

    @Column(name = "overall_score", nullable = false)
    private int overallScore;

    @Column(name = "ats_score", nullable = false)
    private int atsScore;

    @Column(name = "semantic_score", nullable = false)
    private double semanticScore;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "analysis_result", nullable = false)
    private Map<String, Object> analysisResult;

    @Column(name = "created_at", nullable = false, updatable = false)
    private OffsetDateTime createdAt;

    @PrePersist
    void onCreate() {
        if (createdAt == null) {
            createdAt = OffsetDateTime.now(ZoneOffset.UTC);
        }
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof Analysis other)) return false;
        return id != null && Objects.equals(id, other.id);
    }

    @Override
    public int hashCode() {
        return getClass().hashCode();
    }
}

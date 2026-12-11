package com.resumeiq.service;

import com.resumeiq.common.ResourceNotFoundException;
import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.JobDescriptionResponse;
import com.resumeiq.entity.JobDescription;
import com.resumeiq.entity.User;
import com.resumeiq.repository.JobDescriptionRepository;
import com.resumeiq.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

/**
 * Manages user-owned job descriptions with ownership and content-length enforcement.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class JobDescriptionService {

    private static final int MIN_DESCRIPTION_CHARS = 50;

    private final JobDescriptionRepository jobDescriptionRepository;
    private final UserRepository userRepository;

    @Transactional
    public JobDescriptionResponse create(JobDescriptionRequest request, String userEmail) {
        User owner = requireUser(userEmail);
        String cleanTitle = normalizeTitle(request.jobTitle());
        String cleanDescription = normalizeDescription(request.description());

        JobDescription entity = JobDescription.builder()
            .user(owner)
            .jobTitle(cleanTitle)
            .description(cleanDescription)
            .build();

        JobDescription saved = jobDescriptionRepository.save(entity);
        log.info("Created job description id={} userId={}", saved.getId(), owner.getId());
        return JobDescriptionResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public List<JobDescriptionResponse> listForUser(String userEmail) {
        User owner = requireUser(userEmail);
        return jobDescriptionRepository.findAllByUserIdOrderByCreatedAtDesc(owner.getId())
            .stream()
            .map(JobDescriptionResponse::from)
            .toList();
    }

    @Transactional(readOnly = true)
    public JobDescriptionResponse getForUser(UUID id, String userEmail) {
        return JobDescriptionResponse.from(getOwnedEntity(id, userEmail));
    }

    @Transactional(readOnly = true)
    public JobDescription getOwnedEntity(UUID id, String userEmail) {
        User owner = requireUser(userEmail);
        return jobDescriptionRepository.findByIdAndUserId(id, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("JobDescription", "id", id));
    }

    @Transactional
    public JobDescriptionResponse updateForUser(
        UUID id,
        JobDescriptionRequest request,
        String userEmail
    ) {
        User owner = requireUser(userEmail);
        JobDescription job = jobDescriptionRepository.findByIdAndUserId(id, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("JobDescription", "id", id));

        job.setJobTitle(normalizeTitle(request.jobTitle()));
        job.setDescription(normalizeDescription(request.description()));

        JobDescription updated = jobDescriptionRepository.saveAndFlush(job);
        log.info("Updated job description id={} userId={}", updated.getId(), owner.getId());
        return JobDescriptionResponse.from(updated);
    }

    @Transactional
    public void deleteForUser(UUID id, String userEmail) {
        User owner = requireUser(userEmail);
        JobDescription job = jobDescriptionRepository.findByIdAndUserId(id, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("JobDescription", "id", id));
        jobDescriptionRepository.delete(job);
        log.info("Deleted job description id={} userId={}", id, owner.getId());
    }

    private User requireUser(String email) {
        return userRepository.findByEmailIgnoreCase(email)
            .orElseThrow(() -> new ResourceNotFoundException("User", "email", email));
    }

    private static String normalizeTitle(String title) {
        String trimmed = title.trim();
        if (trimmed.length() < 2) {
            throw new IllegalArgumentException("Job title must contain at least 2 non-whitespace characters");
        }
        return trimmed;
    }

    private static String normalizeDescription(String description) {
        String trimmed = description.trim();
        if (trimmed.length() < MIN_DESCRIPTION_CHARS) {
            throw new IllegalArgumentException(
                "Job description must contain at least " + MIN_DESCRIPTION_CHARS + " non-whitespace characters"
            );
        }
        return trimmed;
    }
}

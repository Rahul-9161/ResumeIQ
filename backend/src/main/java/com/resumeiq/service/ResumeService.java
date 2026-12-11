package com.resumeiq.service;

import com.resumeiq.common.ResourceNotFoundException;
import com.resumeiq.dto.ResumeResponse;
import com.resumeiq.entity.Resume;
import com.resumeiq.entity.User;
import com.resumeiq.repository.ResumeRepository;
import com.resumeiq.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;
import java.util.UUID;

/**
 * Manages user-owned resume uploads, metadata queries, and deletions.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class ResumeService {

    private final ResumeRepository resumeRepository;
    private final UserRepository userRepository;
    private final FileStorageService fileStorageService;

    @Transactional
    public ResumeResponse upload(MultipartFile file, String userEmail) {
        User owner = requireUser(userEmail);
        FileStorageService.StoredFile stored = fileStorageService.store(file);

        try {
            Resume resume = Resume.builder()
                .user(owner)
                .originalFileName(stored.originalFileName())
                .storedFileName(stored.storedFileName())
                .fileType(stored.fileType())
                .fileSize(stored.fileSize())
                .storagePath(stored.storagePath())
                .build();

            Resume saved = resumeRepository.saveAndFlush(resume);
            log.info("Stored resume id={} userId={}", saved.getId(), owner.getId());
            return ResumeResponse.from(saved);
        } catch (RuntimeException ex) {
            fileStorageService.deleteIfExists(stored.storedFileName());
            throw ex;
        }
    }

    @Transactional(readOnly = true)
    public List<ResumeResponse> listForUser(String userEmail) {
        User owner = requireUser(userEmail);
        return resumeRepository.findAllByUserIdOrderByUploadedAtDesc(owner.getId())
            .stream()
            .map(ResumeResponse::from)
            .toList();
    }

    @Transactional(readOnly = true)
    public ResumeResponse getForUser(UUID resumeId, String userEmail) {
        return ResumeResponse.from(getOwnedEntity(resumeId, userEmail));
    }

    @Transactional(readOnly = true)
    public Resume getOwnedEntity(UUID resumeId, String userEmail) {
        User owner = requireUser(userEmail);
        return resumeRepository.findByIdAndUserId(resumeId, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("Resume", "id", resumeId));
    }

    @Transactional
    public void deleteForUser(UUID resumeId, String userEmail) {
        User owner = requireUser(userEmail);
        Resume resume = resumeRepository.findByIdAndUserId(resumeId, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("Resume", "id", resumeId));

        String storedFileName = resume.getStoredFileName();
        resumeRepository.delete(resume);
        resumeRepository.flush();
        deleteFileAfterCommit(storedFileName);
        log.info("Deleted resume id={} userId={}", resumeId, owner.getId());
    }

    private void deleteFileAfterCommit(String storedFileName) {
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    fileStorageService.deleteIfExists(storedFileName);
                }
            });
        } else {
            fileStorageService.deleteIfExists(storedFileName);
        }
    }

    private User requireUser(String email) {
        return userRepository.findByEmailIgnoreCase(email)
            .orElseThrow(() -> new ResourceNotFoundException("User", "email", email));
    }
}

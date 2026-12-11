package com.resumeiq.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.client.AiServiceClient;
import com.resumeiq.common.AiServiceException;
import com.resumeiq.common.ResourceNotFoundException;
import com.resumeiq.dto.AiFullAnalysisResponse;
import com.resumeiq.dto.AnalysisResponse;
import com.resumeiq.dto.AnalysisSummaryResponse;
import com.resumeiq.dto.CreateAnalysisRequest;
import com.resumeiq.dto.PagedResponse;
import com.resumeiq.entity.Analysis;
import com.resumeiq.entity.JobDescription;
import com.resumeiq.entity.Resume;
import com.resumeiq.entity.User;
import com.resumeiq.repository.AnalysisRepository;
import com.resumeiq.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Map;
import java.util.UUID;

/**
 * Orchestrates end-to-end resume analysis via the FastAPI AI service,
 * persists results in PostgreSQL, and enforces strict per-user history isolation.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class AnalysisService {

    private static final int DEFAULT_PAGE_SIZE = 20;
    private static final int MAX_PAGE_SIZE = 100;
    private static final TypeReference<Map<String, Object>> MAP_TYPE_REF = new TypeReference<>() {};

    private final AnalysisRepository analysisRepository;
    private final UserRepository userRepository;
    private final ResumeService resumeService;
    private final JobDescriptionService jobDescriptionService;
    private final FileStorageService fileStorageService;
    private final AiServiceClient aiServiceClient;
    private final ObjectMapper objectMapper;

    public AnalysisResponse runAnalysis(CreateAnalysisRequest request, String userEmail) {
        User owner = requireUser(userEmail);
        Resume resume = resumeService.getOwnedEntity(request.resumeId(), userEmail);
        JobDescription job = jobDescriptionService.getOwnedEntity(request.jobDescriptionId(), userEmail);

        byte[] fileBytes = fileStorageService.readBytes(resume.getStoredFileName());

        // Invoke FastAPI outside an active database transaction to avoid holding connections open
        AiFullAnalysisResponse aiResult = aiServiceClient.analyzeFull(
            fileBytes,
            resume.getOriginalFileName(),
            resume.getFileType(),
            job.getDescription(),
            job.getJobTitle()
        );

        validateScores(aiResult);
        Map<String, Object> serializedResult = objectMapper.convertValue(aiResult, MAP_TYPE_REF);

        Analysis entity = Analysis.builder()
            .user(owner)
            .resume(resume)
            .jobDescription(job)
            .overallScore(aiResult.overallScore())
            .atsScore(aiResult.atsScore().total())
            .semanticScore(aiResult.semanticScore())
            .analysisResult(serializedResult)
            .build();

        Analysis saved = analysisRepository.saveAndFlush(entity);
        log.info(
            "Persisted analysis id={} userId={} overallScore={} atsScore={}",
            saved.getId(), owner.getId(), saved.getOverallScore(), saved.getAtsScore()
        );

        return new AnalysisResponse(
            saved.getId(),
            resume.getId(),
            resume.getOriginalFileName(),
            job.getId(),
            job.getJobTitle(),
            saved.getOverallScore(),
            saved.getAtsScore(),
            saved.getSemanticScore(),
            saved.getAnalysisResult(),
            saved.getCreatedAt()
        );
    }

    @Transactional(readOnly = true)
    public PagedResponse<AnalysisSummaryResponse> listForUser(String userEmail, int page, int size) {
        User owner = requireUser(userEmail);
        int safePage = Math.max(0, page);
        int safeSize = size <= 0 ? DEFAULT_PAGE_SIZE : Math.min(size, MAX_PAGE_SIZE);
        Page<AnalysisSummaryResponse> resultPage = analysisRepository
            .findAllByUserIdOrderByCreatedAtDesc(owner.getId(), PageRequest.of(safePage, safeSize))
            .map(AnalysisSummaryResponse::from);
        return PagedResponse.from(resultPage);
    }

    @Transactional(readOnly = true)
    public AnalysisResponse getForUser(UUID analysisId, String userEmail) {
        User owner = requireUser(userEmail);
        Analysis analysis = analysisRepository.findByIdAndUserId(analysisId, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("Analysis", "id", analysisId));
        return AnalysisResponse.from(analysis);
    }

    @Transactional
    public void deleteForUser(UUID analysisId, String userEmail) {
        User owner = requireUser(userEmail);
        Analysis analysis = analysisRepository.findByIdAndUserId(analysisId, owner.getId())
            .orElseThrow(() -> new ResourceNotFoundException("Analysis", "id", analysisId));
        analysisRepository.delete(analysis);
        log.info("Deleted analysis id={} userId={}", analysisId, owner.getId());
    }

    private User requireUser(String email) {
        return userRepository.findByEmailIgnoreCase(email)
            .orElseThrow(() -> new ResourceNotFoundException("User", "email", email));
    }

    private static void validateScores(AiFullAnalysisResponse r) {
        int overall = r.overallScore();
        int ats = r.atsScore().total();
        double semantic = r.semanticScore();
        if (overall < 0 || overall > 100 || ats < 0 || ats > 100
            || Double.isNaN(semantic) || semantic < 0.0 || semantic > 100.0) {
            throw new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "AI service returned out-of-range analysis scores"
            );
        }
    }
}

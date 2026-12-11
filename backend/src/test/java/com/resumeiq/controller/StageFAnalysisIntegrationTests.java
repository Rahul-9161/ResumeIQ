package com.resumeiq.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.client.AiServiceClient;
import com.resumeiq.common.AiServiceException;
import com.resumeiq.dto.AiFullAnalysisResponse;
import com.resumeiq.dto.AnalysisResponse;
import com.resumeiq.dto.CreateAnalysisRequest;
import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.Analysis;
import com.resumeiq.entity.Resume;
import com.resumeiq.repository.AnalysisRepository;
import com.resumeiq.repository.JobDescriptionRepository;
import com.resumeiq.repository.ResumeRepository;
import com.resumeiq.repository.UserRepository;
import com.resumeiq.service.AnalysisService;
import com.resumeiq.service.FileStorageService;
import com.resumeiq.service.JobDescriptionService;
import com.resumeiq.service.ResumeService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class StageFAnalysisIntegrationTests {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private ResumeRepository resumeRepository;

    @Autowired
    private JobDescriptionRepository jobDescriptionRepository;

    @Autowired
    private AnalysisRepository analysisRepository;

    @Autowired
    private FileStorageService fileStorageService;

    @Autowired
    private ResumeService resumeService;

    @Autowired
    private JobDescriptionService jobDescriptionService;

    @MockitoBean
    private AiServiceClient aiServiceClient;

    @AfterEach
    void cleanup() {
        analysisRepository.deleteAll();
        jobDescriptionRepository.deleteAll();
        for (Resume resume : resumeRepository.findAll()) {
            fileStorageService.deleteIfExists(resume.getStoredFileName());
        }
        resumeRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void fullAnalysisOrchestrationPersistsResultSupportsHistoryDetailAndDelete() throws Exception {
        String token = registerUser("Rahul Yadav", "rahul.stagef@example.com");
        byte[] pdfBytes = "%PDF-1.4\nRahul Yadav\nJava Spring Boot PostgreSQL Docker".getBytes(StandardCharsets.UTF_8);
        UUID resumeId = uploadResume(token, "rahul_cv.pdf", pdfBytes);
        String jdText = "Seeking a Java Backend Engineer experienced in Java, Spring Boot, PostgreSQL, REST APIs, and Docker.";
        UUID jobId = createJob(token, "Java Backend Engineer", jdText);

        AiFullAnalysisResponse mockedAi = sampleAiResponse("Java Backend Engineer", 84, 79, 86.25);
        when(aiServiceClient.analyzeFull(
            eq(pdfBytes),
            eq("rahul_cv.pdf"),
            eq(FileStorageService.PDF_MIME),
            eq(jdText),
            eq("Java Backend Engineer")
        )).thenReturn(mockedAi);

        // 1. Run POST /api/v1/analyses -> 201 Created
        CreateAnalysisRequest createReq = new CreateAnalysisRequest(resumeId, jobId);
        MvcResult createRes = mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(createReq)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").isNotEmpty())
            .andExpect(jsonPath("$.resumeId").value(resumeId.toString()))
            .andExpect(jsonPath("$.resumeFileName").value("rahul_cv.pdf"))
            .andExpect(jsonPath("$.jobDescriptionId").value(jobId.toString()))
            .andExpect(jsonPath("$.jobTitle").value("Java Backend Engineer"))
            .andExpect(jsonPath("$.overallScore").value(84))
            .andExpect(jsonPath("$.atsScore").value(79))
            .andExpect(jsonPath("$.semanticScore").value(86.25))
            .andExpect(jsonPath("$.analysisResult.overall_score").value(84))
            .andExpect(jsonPath("$.analysisResult.ats_score.keyword_match").value(76))
            .andExpect(jsonPath("$.analysisResult.skill_gap.matching[0]").value("Docker"))
            .andExpect(jsonPath("$.analysisResult.recommendations[0]").isNotEmpty())
            .andReturn();

        verify(aiServiceClient).analyzeFull(
            eq(pdfBytes),
            eq("rahul_cv.pdf"),
            eq(FileStorageService.PDF_MIME),
            eq(jdText),
            eq("Java Backend Engineer")
        );

        UUID analysisId = UUID.fromString(
            objectMapper.readTree(createRes.getResponse().getContentAsString()).get("id").asText()
        );

        // Verify persisted row & JSONB payload in DB
        Analysis persisted = analysisRepository.findById(analysisId).orElseThrow();
        assertThat(persisted.getOverallScore()).isEqualTo(84);
        assertThat(persisted.getAtsScore()).isEqualTo(79);
        assertThat(persisted.getSemanticScore()).isEqualTo(86.25);
        assertThat(persisted.getAnalysisResult()).containsKey("preferred_skills");
        assertThat(persisted.getAnalysisResult()).containsKey("skill_gap");

        // 2. GET /api/v1/analyses -> returns paginated user history summary (1 item)
        mockMvc.perform(get("/api/v1/analyses")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(1))
            .andExpect(jsonPath("$.totalElements").value(1))
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(20))
            .andExpect(jsonPath("$.content[0].id").value(analysisId.toString()))
            .andExpect(jsonPath("$.content[0].resumeFileName").value("rahul_cv.pdf"))
            .andExpect(jsonPath("$.content[0].jobTitle").value("Java Backend Engineer"))
            .andExpect(jsonPath("$.content[0].overallScore").value(84));

        // 3. GET /api/v1/analyses/{id} -> returns full persisted payload
        mockMvc.perform(get("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(analysisId.toString()))
            .andExpect(jsonPath("$.analysisResult.overall_score").value(84));

        // 4. DELETE /api/v1/analyses/{id} -> 204 No Content, then 404
        mockMvc.perform(delete("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNoContent());

        assertThat(analysisRepository.findById(analysisId)).isEmpty();

        mockMvc.perform(get("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNotFound());
    }

    @Test
    void enforcesStrictCrossUserOwnershipForAnalysisCreationHistoryGetAndDelete() throws Exception {
        String ownerToken = registerUser("Owner User", "owner.f@example.com");
        String intruderToken = registerUser("Intruder User", "intruder.f@example.com");

        byte[] pdfBytes = "%PDF-1.4\nOwner resume".getBytes(StandardCharsets.UTF_8);
        UUID ownerResumeId = uploadResume(ownerToken, "owner.pdf", pdfBytes);
        String jdText = "Looking for Senior Spring Boot Developer with PostgreSQL, Kubernetes, Docker, and Git.";
        UUID ownerJobId = createJob(ownerToken, "Senior Spring Boot Developer", jdText);

        UUID intruderResumeId = uploadResume(intruderToken, "intruder.pdf", pdfBytes);
        UUID intruderJobId = createJob(intruderToken, "Intruder Job", jdText);

        // Intruder cannot run analysis using owner's resume or owner's job description -> 404, AI not called
        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + intruderToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(ownerResumeId, intruderJobId))))
            .andExpect(status().isNotFound());

        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + intruderToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(intruderResumeId, ownerJobId))))
            .andExpect(status().isNotFound());

        verifyNoInteractions(aiServiceClient);

        // Owner creates valid analysis
        when(aiServiceClient.analyzeFull(any(), any(), any(), any(), any()))
            .thenReturn(sampleAiResponse("Senior Spring Boot Developer", 76, 72, 80.0));

        MvcResult created = mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + ownerToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(ownerResumeId, ownerJobId))))
            .andExpect(status().isCreated())
            .andReturn();

        String analysisId = objectMapper.readTree(created.getResponse().getContentAsString())
            .get("id").asText();

        // Intruder history is empty, GET/{id} is 404, DELETE/{id} is 404
        mockMvc.perform(get("/api/v1/analyses")
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.totalElements").value(0));

        mockMvc.perform(get("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isNotFound());

        mockMvc.perform(delete("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isNotFound());

        assertThat(analysisRepository.findById(UUID.fromString(analysisId))).isPresent();
    }

    @Test
    void handlesMissingResourcesMissingStoredFileAndAiServiceFailuresSafely() throws Exception {
        String token = registerUser("Failure Tester", "failures.f@example.com");
        byte[] pdfBytes = "%PDF-1.4\nContent".getBytes(StandardCharsets.UTF_8);
        UUID resumeId = uploadResume(token, "test.pdf", pdfBytes);
        String jdText = "Software engineer role requiring Python, FastAPI, Docker, PostgreSQL, and Linux.";
        UUID jobId = createJob(token, "Backend Engineer", jdText);

        // 1. Missing resumeId / jobDescriptionId -> 404
        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(UUID.randomUUID(), jobId))))
            .andExpect(status().isNotFound());

        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, UUID.randomUUID()))))
            .andExpect(status().isNotFound());

        // 2. Python AI service unavailable -> 503 and nothing persisted
        doThrow(new AiServiceException(HttpStatus.SERVICE_UNAVAILABLE, "AI service is currently unavailable"))
            .when(aiServiceClient).analyzeFull(any(), any(), any(), any(), any());

        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, jobId))))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.status").value(503))
            .andExpect(jsonPath("$.message").value("AI service is currently unavailable"));

        // 3. Python 422 validation error -> 422 and nothing persisted
        doThrow(new AiServiceException(HttpStatus.UNPROCESSABLE_ENTITY, "Resume text could not be extracted"))
            .when(aiServiceClient).analyzeFull(any(), any(), any(), any(), any());

        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, jobId))))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(jsonPath("$.status").value(422));

        // 4. Stored resume file missing on disk -> 404 without leaking path
        Resume stored = resumeRepository.findById(resumeId).orElseThrow();
        fileStorageService.deleteIfExists(stored.getStoredFileName());

        MvcResult missingFileRes = mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, jobId))))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.status").value(404))
            .andReturn();

        assertThat(missingFileRes.getResponse().getContentAsString()).doesNotContain(stored.getStoredFileName());
        assertThat(analysisRepository.count()).isZero();
    }

    @Test
    void databasePersistenceFailurePropagatesCleanlyWithoutSilentSuccess() {
        String email = "db.failure@example.com";
        userRepository.saveAndFlush(com.resumeiq.entity.User.builder()
            .email(email)
            .password("hash")
            .firstName("Db")
            .lastName("Fail")
            .build());

        Resume resume = resumeRepository.saveAndFlush(Resume.builder()
            .user(userRepository.findByEmailIgnoreCase(email).orElseThrow())
            .originalFileName("cv.pdf")
            .storedFileName("nonexistent-unit.pdf")
            .fileType(FileStorageService.PDF_MIME)
            .fileSize(100L)
            .storagePath("nonexistent-unit.pdf")
            .build());

        com.resumeiq.entity.JobDescription job = jobDescriptionRepository.saveAndFlush(
            com.resumeiq.entity.JobDescription.builder()
                .user(userRepository.findByEmailIgnoreCase(email).orElseThrow())
                .jobTitle("Java Engineer")
                .description("Java, Spring Boot, PostgreSQL, Docker, Kubernetes, REST APIs, and Git.")
                .build()
        );

        AnalysisRepository failingRepo = mock(AnalysisRepository.class);
        FileStorageService mockStorage = mock(FileStorageService.class);
        AiServiceClient mockAi = mock(AiServiceClient.class);

        when(mockStorage.readBytes("nonexistent-unit.pdf")).thenReturn("%PDF-1.4\nhello".getBytes(StandardCharsets.UTF_8));
        when(mockAi.analyzeFull(any(), any(), any(), any(), any()))
            .thenReturn(sampleAiResponse("Java Engineer", 80, 75, 82.0));
        when(failingRepo.saveAndFlush(any(Analysis.class)))
            .thenThrow(new DataAccessResourceFailureException("Simulated DB write failure"));

        AnalysisService isolatedService = new AnalysisService(
            failingRepo,
            userRepository,
            resumeService,
            jobDescriptionService,
            mockStorage,
            mockAi,
            objectMapper
        );

        assertThatThrownBy(() -> isolatedService.runAnalysis(
            new CreateAnalysisRequest(resume.getId(), job.getId()), email
        ))
            .isInstanceOf(DataAccessResourceFailureException.class);
    }

    private String registerUser(String name, String email) throws Exception {
        RegisterRequest req = new RegisterRequest(name, email, "StrongPass123!");
        MvcResult res = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(req)))
            .andExpect(status().isCreated())
            .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString())
            .get("accessToken").asText();
    }

    private UUID uploadResume(String token, String filename, byte[] bytes) throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", filename, FileStorageService.PDF_MIME, bytes);
        MvcResult res = mockMvc.perform(multipart("/api/v1/resumes")
                .file(file)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isCreated())
            .andReturn();
        return UUID.fromString(objectMapper.readTree(res.getResponse().getContentAsString()).get("id").asText());
    }

    private UUID createJob(String token, String title, String description) throws Exception {
        MvcResult res = mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new JobDescriptionRequest(title, description))))
            .andExpect(status().isCreated())
            .andReturn();
        return UUID.fromString(objectMapper.readTree(res.getResponse().getContentAsString()).get("id").asText());
    }

    private static AiFullAnalysisResponse sampleAiResponse(
        String jobTitle,
        int overallScore,
        int atsTotal,
        double semanticScore
    ) {
        return new AiFullAnalysisResponse(
            overallScore,
            new AiFullAnalysisResponse.AtsScoreDetail(atsTotal, 76, 85, 83),
            semanticScore,
            new AiFullAnalysisResponse.SkillGapDetail(
                List.of("Docker", "Java", "PostgreSQL", "Spring Boot"),
                List.of("Kubernetes"),
                List.of("Python"),
                0.8
            ),
            new AiFullAnalysisResponse.PreferredSkillsDetail(
                List.of("AWS"),
                List.of(),
                List.of("AWS")
            ),
            new AiFullAnalysisResponse.ResumeParseDetail(
                "Rahul Yadav",
                "rahul@example.com",
                null,
                "Backend Developer",
                List.of("Docker", "Java", "PostgreSQL", "Python", "Spring Boot"),
                List.of(),
                List.of(),
                List.of(),
                List.of(),
                "Rahul Yadav Java Spring Boot"
            ),
            new AiFullAnalysisResponse.JobParseDetail(
                jobTitle,
                List.of("Docker", "Java", "Kubernetes", "PostgreSQL", "Spring Boot"),
                List.of("AWS"),
                List.of(),
                "Senior",
                5,
                List.of(),
                "Full-time"
            ),
            List.of("Add verified Kubernetes deployment experience to improve coverage.")
        );
    }
}

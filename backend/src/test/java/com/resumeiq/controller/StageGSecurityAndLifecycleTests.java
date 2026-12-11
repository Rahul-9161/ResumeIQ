package com.resumeiq.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.client.AiServiceClient;
import com.resumeiq.dto.AiFullAnalysisResponse;
import com.resumeiq.dto.CreateAnalysisRequest;
import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.Resume;
import com.resumeiq.entity.User;
import com.resumeiq.repository.AnalysisRepository;
import com.resumeiq.repository.JobDescriptionRepository;
import com.resumeiq.repository.ResumeRepository;
import com.resumeiq.repository.UserRepository;
import com.resumeiq.service.FileStorageService;
import com.resumeiq.service.ResumeService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.transaction.support.TransactionTemplate;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class StageGSecurityAndLifecycleTests {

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
    private ResumeService realResumeService;

    @Autowired
    private TransactionTemplate transactionTemplate;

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
    void analysisHistorySupportsPaginationDefaultsAndMaxSizeClamping() throws Exception {
        String token = registerUser("Paginator", "paginator.g@example.com");
        UUID resumeId = uploadPdf(token, "cv.pdf");
        UUID jobId = createJob(token, "Backend Engineer");

        when(aiServiceClient.analyzeFull(any(), any(), any(), any(), any()))
            .thenReturn(sampleAiResponse(80, 75, 81.0))
            .thenReturn(sampleAiResponse(88, 82, 90.0));

        for (int i = 0; i < 2; i++) {
            mockMvc.perform(post("/api/v1/analyses")
                    .header("Authorization", "Bearer " + token)
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, jobId))))
                .andExpect(status().isCreated());
        }

        // Page 0, size 1
        mockMvc.perform(get("/api/v1/analyses?page=0&size=1")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(1))
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(1))
            .andExpect(jsonPath("$.totalElements").value(2))
            .andExpect(jsonPath("$.totalPages").value(2))
            .andExpect(jsonPath("$.last").value(false));

        // Page 1, size 1
        mockMvc.perform(get("/api/v1/analyses?page=1&size=1")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(1))
            .andExpect(jsonPath("$.page").value(1))
            .andExpect(jsonPath("$.last").value(true));

        // Negative page & oversized page size are clamped cleanly (max size = 100)
        mockMvc.perform(get("/api/v1/analyses?page=-3&size=999")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(100))
            .andExpect(jsonPath("$.content.length()").value(2));
    }

    @Test
    void resumeUploadRollsBackStoredDiskFileWhenDatabaseSaveFails(@TempDir Path tempDir) throws Exception {
        com.resumeiq.config.FileStorageProperties props = new com.resumeiq.config.FileStorageProperties();
        props.setUploadDir(tempDir.toString());
        props.setMaxFileSize(10_485_760L);
        props.setAllowedTypes(List.of(FileStorageService.PDF_MIME, FileStorageService.DOCX_MIME));

        FileStorageService isolatedStorage = new FileStorageService(props);
        ResumeRepository failingResumeRepo = mock(ResumeRepository.class);
        UserRepository mockUserRepo = mock(UserRepository.class);

        when(mockUserRepo.findByEmailIgnoreCase("user@example.com"))
            .thenReturn(Optional.of(User.builder().id(UUID.randomUUID()).email("user@example.com").build()));
        when(failingResumeRepo.saveAndFlush(any(Resume.class)))
            .thenThrow(new DataIntegrityViolationException("Simulated DB persistence error"));

        ResumeService service = new ResumeService(failingResumeRepo, mockUserRepo, isolatedStorage);
        MockMultipartFile file = new MockMultipartFile(
            "file", "cv.pdf", FileStorageService.PDF_MIME, "%PDF-1.4\nhello".getBytes(StandardCharsets.UTF_8)
        );

        assertThatThrownBy(() -> service.upload(file, "user@example.com"))
            .isInstanceOf(DataIntegrityViolationException.class);

        // No orphaned files may remain in tempDir
        try (var stream = Files.list(tempDir)) {
            assertThat(stream.count()).isZero();
        }
    }

    @Test
    void deletingResumeOrJobCascadesAssociatedAnalysesWithoutOrphans() throws Exception {
        String token = registerUser("Cascade Tester", "cascade.g@example.com");
        UUID resumeA = uploadPdf(token, "a.pdf");
        UUID resumeB = uploadPdf(token, "b.pdf");
        UUID jobA = createJob(token, "Job A");
        UUID jobB = createJob(token, "Job B");

        when(aiServiceClient.analyzeFull(any(), any(), any(), any(), any()))
            .thenReturn(sampleAiResponse(75, 70, 78.0));

        // Analysis 1 linked to resumeA + jobA; Analysis 2 linked to resumeB + jobB
        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeA, jobA))))
            .andExpect(status().isCreated());

        mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeB, jobB))))
            .andExpect(status().isCreated());

        assertThat(analysisRepository.count()).isEqualTo(2);

        String storedFileA = resumeRepository.findById(resumeA).orElseThrow().getStoredFileName();
        Path pathA = fileStorageService.resolveSafePath(storedFileA);
        assertThat(Files.exists(pathA)).isTrue();

        // Deleting resumeA removes stored fileA and cascades Analysis 1, keeping Analysis 2 intact
        mockMvc.perform(delete("/api/v1/resumes/" + resumeA)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNoContent());

        assertThat(Files.exists(pathA)).isFalse();
        assertThat(analysisRepository.count()).isEqualTo(1);

        // Deleting jobB cascades Analysis 2 cleanly
        mockMvc.perform(delete("/api/v1/jobs/" + jobB)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNoContent());

        assertThat(analysisRepository.count()).isZero();
    }

    @Test
    void deleteResumePreservesDiskFileWhenTransactionRollsBack() throws Exception {
        String email = "rollback.delete@example.com";
        String token = registerUser("Rollback User", email);
        UUID resumeId = uploadPdf(token, "rollback.pdf");

        String storedName = resumeRepository.findById(resumeId).orElseThrow().getStoredFileName();
        Path diskPath = fileStorageService.resolveSafePath(storedName);
        assertThat(Files.exists(diskPath)).isTrue();

        transactionTemplate.executeWithoutResult(status -> {
            realResumeService.deleteForUser(resumeId, email);
            status.setRollbackOnly();
        });

        // After rollback, both DB row and stored disk file remain intact
        assertThat(resumeRepository.findById(resumeId)).isPresent();
        assertThat(Files.exists(diskPath)).isTrue();
    }

    @Test
    void productionProfileRequiresExplicitSecretsWithoutDevFallbacks() throws Exception {
        String prodYaml = Files.readString(Path.of("src/main/resources/application-prod.yml"), StandardCharsets.UTF_8);
        assertThat(prodYaml).contains("${DB_PASSWORD}");
        assertThat(prodYaml).contains("${JWT_SECRET}");
        assertThat(prodYaml).contains("${AI_SERVICE_API_KEY}");
        assertThat(prodYaml).doesNotContain("internal-dev-key");
        assertThat(prodYaml).doesNotContain("dev-secret-key");
    }

    @Test
    void preventsRoleEscalationSqlInjectionAndUnauthorizedCorsOrigins() throws Exception {
        // Attempt role escalation via extra "role":"ADMIN" field in registration JSON
        String payload = """
            {
              "name": "Regular User",
              "email": "regular.g@example.com",
              "password": "StrongPassword123!",
              "role": "ADMIN"
            }
            """;

        mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.user.role").value("USER"));

        User stored = userRepository.findByEmailIgnoreCase("regular.g@example.com").orElseThrow();
        assertThat(stored.getRole()).isEqualTo("USER");

        // SQL injection string in jobTitle cannot break query parameterization
        String token = objectMapper.readTree(
            mockMvc.perform(post("/api/v1/auth/login")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"email\":\"regular.g@example.com\",\"password\":\"StrongPassword123!\"}"))
                .andReturn().getResponse().getContentAsString()
        ).get("accessToken").asText();

        String sqliTitle = "Java'; DROP TABLE analyses; --";
        createJob(token, sqliTitle);
        assertThat(jobDescriptionRepository.count()).isEqualTo(1);

        // CORS allows configured frontend origin and rejects unknown origins
        mockMvc.perform(options("/api/v1/auth/login")
                .header("Origin", "http://127.0.0.1:5173")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isOk())
            .andExpect(header().string("Access-Control-Allow-Origin", "http://127.0.0.1:5173"));

        mockMvc.perform(options("/api/v1/auth/login")
                .header("Origin", "https://evil.example.com")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
    }

    private String registerUser(String name, String email) throws Exception {
        RegisterRequest req = new RegisterRequest(name, email, "StrongPass123!");
        MvcResult res = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(req)))
            .andExpect(status().isCreated())
            .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString()).get("accessToken").asText();
    }

    private UUID uploadPdf(String token, String filename) throws Exception {
        MockMultipartFile file = new MockMultipartFile(
            "file", filename, FileStorageService.PDF_MIME, "%PDF-1.4\nResume".getBytes(StandardCharsets.UTF_8)
        );
        MvcResult res = mockMvc.perform(multipart("/api/v1/resumes")
                .file(file)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isCreated())
            .andReturn();
        return UUID.fromString(objectMapper.readTree(res.getResponse().getContentAsString()).get("id").asText());
    }

    private UUID createJob(String token, String title) throws Exception {
        String jd = "Seeking a Backend Engineer experienced in Java, Spring Boot, PostgreSQL, Docker, and Git.";
        MvcResult res = mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new JobDescriptionRequest(title, jd))))
            .andExpect(status().isCreated())
            .andReturn();
        return UUID.fromString(objectMapper.readTree(res.getResponse().getContentAsString()).get("id").asText());
    }

    private static AiFullAnalysisResponse sampleAiResponse(int overall, int ats, double semantic) {
        return new AiFullAnalysisResponse(
            overall,
            new AiFullAnalysisResponse.AtsScoreDetail(ats, 75, 85, 83),
            semantic,
            new AiFullAnalysisResponse.SkillGapDetail(List.of("Docker", "Java"), List.of(), List.of(), 1.0),
            new AiFullAnalysisResponse.PreferredSkillsDetail(List.of(), List.of(), List.of()),
            new AiFullAnalysisResponse.ResumeParseDetail(
                "Candidate", null, null, null, List.of("Docker", "Java"),
                List.of(), List.of(), List.of(), List.of(), "Resume"
            ),
            new AiFullAnalysisResponse.JobParseDetail(
                "Backend Engineer", List.of("Docker", "Java"), List.of(),
                List.of(), null, null, List.of(), null
            ),
            List.of("Strong alignment.")
        );
    }
}

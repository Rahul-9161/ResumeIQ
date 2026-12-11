package com.resumeiq;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.client.AiServiceClient;
import com.resumeiq.dto.AiFullAnalysisResponse;
import com.resumeiq.dto.CreateAnalysisRequest;
import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.Resume;
import com.resumeiq.repository.AnalysisRepository;
import com.resumeiq.repository.JobDescriptionRepository;
import com.resumeiq.repository.ResumeRepository;
import com.resumeiq.repository.UserRepository;
import com.resumeiq.service.FileStorageService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * Opt-in live PostgreSQL 16 + pgvector + Flyway V1/V2 + Hibernate ddl-auto=validate
 * verification suite (run via {@code mvn test -Dtest=PostgreSqlRuntimeVerification}).
 */
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("dev")
@TestPropertySource(properties = {
    "file-storage.upload-dir=${java.io.tmpdir}/resumeiq-pg-verify-uploads"
})
class PostgreSqlRuntimeVerification {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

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

    @MockitoBean
    private AiServiceClient aiServiceClient;

    private final List<String> createdEmails = new java.util.ArrayList<>();

    @AfterEach
    void cleanupOnlyCreatedTestData() {
        for (String email : createdEmails) {
            userRepository.findByEmailIgnoreCase(email).ifPresent(user -> {
                for (Resume r : resumeRepository.findAllByUserIdOrderByUploadedAtDesc(user.getId())) {
                    fileStorageService.deleteIfExists(r.getStoredFileName());
                }
                userRepository.delete(user);
            });
        }
        createdEmails.clear();
    }

    @Test
    void verifiesPostgreSql16ExtensionsFlywayV1V2JsonbAndCascadeWorkflow() throws Exception {
        // 1. Confirm live PostgreSQL (not H2)
        String dbVersion = jdbcTemplate.queryForObject("SELECT version()", String.class);
        assertThat(dbVersion).contains("PostgreSQL 16");

        List<String> installedExtensions = jdbcTemplate.queryForList(
            "SELECT extname FROM pg_extension WHERE extname IN ('vector', 'uuid-ossp') ORDER BY extname",
            String.class
        );
        assertThat(installedExtensions).containsExactly("uuid-ossp", "vector");

        // 2. Verify Flyway V1 and V2 succeeded
        List<Map<String, Object>> migrations = jdbcTemplate.queryForList(
            "SELECT version, description, success FROM flyway_schema_history WHERE version IS NOT NULL ORDER BY installed_rank"
        );
        assertThat(migrations).hasSizeGreaterThanOrEqualTo(2);
        assertThat(migrations)
            .anySatisfy(m -> {
                assertThat(m.get("version")).isEqualTo("1");
                assertThat(m.get("success")).isEqualTo(true);
            })
            .anySatisfy(m -> {
                assertThat(m.get("version")).isEqualTo("2");
                assertThat(m.get("success")).isEqualTo(true);
            });

        // 3. Verify PostgreSQL column types (UUID and JSONB)
        String analysisResultDataType = jdbcTemplate.queryForObject(
            "SELECT data_type FROM information_schema.columns WHERE table_name = 'analyses' AND column_name = 'analysis_result'",
            String.class
        );
        assertThat(analysisResultDataType).isEqualTo("jsonb");

        String userIdType = jdbcTemplate.queryForObject(
            "SELECT data_type FROM information_schema.columns WHERE table_name = 'users' AND column_name = 'id'",
            String.class
        );
        assertThat(userIdType).isEqualTo("uuid");

        // 4. End-to-end Auth, Resume, Job, JSONB Analysis persistence & Cascade Delete against PostgreSQL
        String uniqueEmail = "pg.verify." + UUID.randomUUID().toString().substring(0, 8) + "@example.com";
        createdEmails.add(uniqueEmail);

        MvcResult regRes = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(
                    new RegisterRequest("Postgres Verifier", uniqueEmail, "StrongPass123!")
                )))
            .andExpect(status().isCreated())
            .andReturn();

        String token = objectMapper.readTree(regRes.getResponse().getContentAsString())
            .get("accessToken").asText();

        mockMvc.perform(post("/api/v1/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"" + uniqueEmail + "\",\"password\":\"StrongPass123!\"}"))
            .andExpect(status().isOk());

        MockMultipartFile pdf = new MockMultipartFile(
            "file", "pg_resume.pdf", FileStorageService.PDF_MIME,
            "%PDF-1.4\nPostgreSQL verification resume".getBytes(StandardCharsets.UTF_8)
        );
        MvcResult uploadRes = mockMvc.perform(multipart("/api/v1/resumes")
                .file(pdf)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isCreated())
            .andReturn();

        UUID resumeId = UUID.fromString(
            objectMapper.readTree(uploadRes.getResponse().getContentAsString()).get("id").asText()
        );
        String storedFileName = resumeRepository.findById(resumeId).orElseThrow().getStoredFileName();
        Path diskPath = fileStorageService.resolveSafePath(storedFileName);
        assertThat(Files.exists(diskPath)).isTrue();

        String jd = "Seeking a Senior Java Engineer with PostgreSQL, pgvector, Spring Boot, Docker, and Kubernetes experience.";
        MvcResult jobRes = mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new JobDescriptionRequest("Senior Java Engineer", jd))))
            .andExpect(status().isCreated())
            .andReturn();

        UUID jobId = UUID.fromString(
            objectMapper.readTree(jobRes.getResponse().getContentAsString()).get("id").asText()
        );

        mockMvc.perform(put("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new JobDescriptionRequest("Principal Java Engineer", jd))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.jobTitle").value("Principal Java Engineer"));

        when(aiServiceClient.analyzeFull(any(), any(), any(), any(), any()))
            .thenReturn(new AiFullAnalysisResponse(
                86,
                new AiFullAnalysisResponse.AtsScoreDetail(81, 79, 90, 83),
                89.4,
                new AiFullAnalysisResponse.SkillGapDetail(
                    List.of("Docker", "Java", "PostgreSQL", "Spring Boot"),
                    List.of("Kubernetes"),
                    List.of(),
                    0.8
                ),
                new AiFullAnalysisResponse.PreferredSkillsDetail(List.of(), List.of(), List.of()),
                new AiFullAnalysisResponse.ResumeParseDetail(
                    "Postgres Verifier", uniqueEmail, null, null,
                    List.of("Docker", "Java", "PostgreSQL", "Spring Boot"),
                    List.of(), List.of(), List.of(), List.of(), "Resume"
                ),
                new AiFullAnalysisResponse.JobParseDetail(
                    "Principal Java Engineer",
                    List.of("Docker", "Java", "Kubernetes", "PostgreSQL", "Spring Boot"),
                    List.of(), List.of(), "Senior", 5, List.of(), "Full-time"
                ),
                List.of("Highlight Kubernetes deployments.")
            ));

        MvcResult analysisRes = mockMvc.perform(post("/api/v1/analyses")
                .header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(new CreateAnalysisRequest(resumeId, jobId))))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.overallScore").value(86))
            .andExpect(jsonPath("$.analysisResult.overall_score").value(86))
            .andReturn();

        UUID analysisId = UUID.fromString(
            objectMapper.readTree(analysisRes.getResponse().getContentAsString()).get("id").asText()
        );

        // Verify PostgreSQL JSONB query operators work natively on stored analysis_result
        Integer jsonbOverall = jdbcTemplate.queryForObject(
            "SELECT (analysis_result->>'overall_score')::int FROM analyses WHERE id = ?",
            Integer.class,
            analysisId
        );
        assertThat(jsonbOverall).isEqualTo(86);

        mockMvc.perform(get("/api/v1/analyses/" + analysisId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.analysisResult.skill_gap.matching[2]").value("PostgreSQL"));

        mockMvc.perform(get("/api/v1/analyses?page=0&size=20")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.totalElements").value(1));

        // 5. Cascade deletion: deleting Resume deletes stored disk file & cascades Analysis row in PostgreSQL
        mockMvc.perform(delete("/api/v1/resumes/" + resumeId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNoContent());

        assertThat(Files.exists(diskPath)).isFalse();
        assertThat(analysisRepository.findById(analysisId)).isEmpty();
        assertThat(jobDescriptionRepository.findById(jobId)).isPresent();
    }
}

package com.resumeiq.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.Resume;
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
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class StageDResumeJobIntegrationTests {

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
    private FileStorageService fileStorageService;

    @AfterEach
    void cleanup() {
        for (Resume resume : resumeRepository.findAll()) {
            fileStorageService.deleteIfExists(resume.getStoredFileName());
        }
        jobDescriptionRepository.deleteAll();
        resumeRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void resumeUploadSupportsPdfAndDocxListGetDeleteAndStoresSafely() throws Exception {
        String token = registerAndGetToken("Alice Owner", "alice@resumeiq.com");

        // 1. Valid PDF upload (including path-traversal attempt in client filename)
        MockMultipartFile pdfFile = new MockMultipartFile(
            "file",
            "../../secret/resume.pdf",
            FileStorageService.PDF_MIME,
            "%PDF-1.4\n1 0 obj\n<<>>\nendobj\n".getBytes(StandardCharsets.UTF_8)
        );

        MvcResult pdfRes = mockMvc.perform(multipart("/api/v1/resumes")
                .file(pdfFile)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").isNotEmpty())
            .andExpect(jsonPath("$.originalFileName").value("resume.pdf"))
            .andExpect(jsonPath("$.fileType").value(FileStorageService.PDF_MIME))
            .andExpect(jsonPath("$.storagePath").doesNotExist())
            .andReturn();

        UUID pdfId = UUID.fromString(
            objectMapper.readTree(pdfRes.getResponse().getContentAsString()).get("id").asText()
        );
        Resume storedPdf = resumeRepository.findById(pdfId).orElseThrow();
        assertThat(storedPdf.getStoredFileName()).matches("[0-9a-f\\-]{36}\\.pdf");
        Path storedPath = fileStorageService.resolveSafePath(storedPdf.getStoredFileName());
        assertThat(Files.exists(storedPath)).isTrue();

        // 2. Valid DOCX upload
        MockMultipartFile docxFile = new MockMultipartFile(
            "file",
            "candidate_cv.docx",
            FileStorageService.DOCX_MIME,
            minimalDocxBytes()
        );

        mockMvc.perform(multipart("/api/v1/resumes")
                .file(docxFile)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.originalFileName").value("candidate_cv.docx"))
            .andExpect(jsonPath("$.fileType").value(FileStorageService.DOCX_MIME));

        // 3. List resumes -> returns 2 items
        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(2));

        // 4. Get single resume metadata
        mockMvc.perform(get("/api/v1/resumes/" + pdfId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(pdfId.toString()))
            .andExpect(jsonPath("$.originalFileName").value("resume.pdf"));

        // 5. Delete resume removes DB row and stored disk file
        mockMvc.perform(delete("/api/v1/resumes/" + pdfId)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isNoContent());

        assertThat(resumeRepository.findById(pdfId)).isEmpty();
        assertThat(Files.exists(storedPath)).isFalse();
    }

    @Test
    void resumeUploadRejectsInvalidTypesOversizedAndBadSignatures() throws Exception {
        String token = registerAndGetToken("Validator User", "validator@resumeiq.com");

        // 1. Empty file -> 400
        MockMultipartFile emptyFile = new MockMultipartFile(
            "file", "empty.pdf", FileStorageService.PDF_MIME, new byte[0]
        );
        mockMvc.perform(multipart("/api/v1/resumes")
                .file(emptyFile)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400));

        // 2. Unsupported extension (.txt) -> 415
        MockMultipartFile txtFile = new MockMultipartFile(
            "file", "notes.txt", MediaType.TEXT_PLAIN_VALUE, "plain text".getBytes(StandardCharsets.UTF_8)
        );
        mockMvc.perform(multipart("/api/v1/resumes")
                .file(txtFile)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnsupportedMediaType())
            .andExpect(jsonPath("$.status").value(415));

        // 3. Misleading extension / invalid PDF magic signature -> 415
        MockMultipartFile fakePdf = new MockMultipartFile(
            "file", "malware.pdf", FileStorageService.PDF_MIME, "MZ-not-a-pdf".getBytes(StandardCharsets.UTF_8)
        );
        mockMvc.perform(multipart("/api/v1/resumes")
                .file(fakePdf)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnsupportedMediaType())
            .andExpect(jsonPath("$.status").value(415));

        // 4. Plain ZIP disguised as DOCX (missing word/document.xml) -> 415
        MockMultipartFile fakeDocx = new MockMultipartFile(
            "file", "archive.docx", FileStorageService.DOCX_MIME, minimalZipWithoutDocx()
        );
        mockMvc.perform(multipart("/api/v1/resumes")
                .file(fakeDocx)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isUnsupportedMediaType())
            .andExpect(jsonPath("$.status").value(415));

        // 5. Oversized upload (> 10 MB) -> 413
        byte[] oversized = new byte[10 * 1024 * 1024 + 64];
        System.arraycopy("%PDF-1.4".getBytes(StandardCharsets.US_ASCII), 0, oversized, 0, 8);
        MockMultipartFile hugePdf = new MockMultipartFile(
            "file", "huge.pdf", FileStorageService.PDF_MIME, oversized
        );
        mockMvc.perform(multipart("/api/v1/resumes")
                .file(hugePdf)
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isPayloadTooLarge())
            .andExpect(jsonPath("$.status").value(413));
    }

    @Test
    void resumeOwnershipPreventsCrossUserReadAndDelete() throws Exception {
        String ownerToken = registerAndGetToken("User One", "one@resumeiq.com");
        String intruderToken = registerAndGetToken("User Two", "two@resumeiq.com");

        MockMultipartFile pdf = new MockMultipartFile(
            "file",
            "private.pdf",
            FileStorageService.PDF_MIME,
            "%PDF-1.4\nprivate".getBytes(StandardCharsets.UTF_8)
        );
        MvcResult uploadRes = mockMvc.perform(multipart("/api/v1/resumes")
                .file(pdf)
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isCreated())
            .andReturn();

        String resumeId = objectMapper.readTree(uploadRes.getResponse().getContentAsString())
            .get("id").asText();

        // Intruder cannot list, fetch, or delete User One's resume
        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(0));

        mockMvc.perform(get("/api/v1/resumes/" + resumeId)
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.status").value(404));

        mockMvc.perform(delete("/api/v1/resumes/" + resumeId)
                .header("Authorization", "Bearer " + intruderToken))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.status").value(404));

        // Owner still owns intact resume
        mockMvc.perform(get("/api/v1/resumes/" + resumeId)
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.originalFileName").value("private.pdf"));
    }

    @Test
    void jobDescriptionCrudValidationAndCrossUserIsolationWork() throws Exception {
        String ownerToken = registerAndGetToken("Hiring Manager", "manager@resumeiq.com");
        String otherToken = registerAndGetToken("Other Manager", "other@resumeiq.com");

        // 1. Validation: short description (< 50 chars) & padded whitespace (< 50 trimmed) -> 400
        JobDescriptionRequest tooShort = new JobDescriptionRequest("Java Dev", "Short description");
        mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + ownerToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(tooShort)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.validationErrors.description").exists());

        JobDescriptionRequest paddedShort = new JobDescriptionRequest(
            "Java Dev",
            "          Java Spring Boot only                      "
        );
        mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + ownerToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(paddedShort)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400));

        // 2. Create valid job description -> 201
        String validJd = "We are seeking a Java Developer experienced in Spring Boot, PostgreSQL, REST APIs, Docker, and Git.";
        JobDescriptionRequest createReq = new JobDescriptionRequest("Java Developer", validJd);

        MvcResult createRes = mockMvc.perform(post("/api/v1/jobs")
                .header("Authorization", "Bearer " + ownerToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(createReq)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.jobTitle").value("Java Developer"))
            .andExpect(jsonPath("$.description").value(validJd))
            .andReturn();

        JsonNode createdJson = objectMapper.readTree(createRes.getResponse().getContentAsString());
        String jobId = createdJson.get("id").asText();

        // 3. List & Get for owner
        mockMvc.perform(get("/api/v1/jobs")
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(1));

        mockMvc.perform(get("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(jobId));

        // 4. Cross-user GET, PUT, DELETE -> 404
        JobDescriptionRequest updateReq = new JobDescriptionRequest(
            "Senior Java Developer",
            "Updated requirements: Java 21, Spring Boot 3, Microservices, PostgreSQL, Kubernetes, and CI/CD."
        );

        mockMvc.perform(get("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + otherToken))
            .andExpect(status().isNotFound());

        mockMvc.perform(put("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + otherToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(updateReq)))
            .andExpect(status().isNotFound());

        mockMvc.perform(delete("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + otherToken))
            .andExpect(status().isNotFound());

        // 5. Owner Update -> 200, then Delete -> 204, then Get -> 404
        mockMvc.perform(put("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + ownerToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(updateReq)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.jobTitle").value("Senior Java Developer"));

        mockMvc.perform(delete("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isNoContent());

        mockMvc.perform(get("/api/v1/jobs/" + jobId)
                .header("Authorization", "Bearer " + ownerToken))
            .andExpect(status().isNotFound());
    }

    private String registerAndGetToken(String name, String email) throws Exception {
        RegisterRequest req = new RegisterRequest(name, email, "StrongPass123!");
        MvcResult res = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(req)))
            .andExpect(status().isCreated())
            .andReturn();
        return objectMapper.readTree(res.getResponse().getContentAsString())
            .get("accessToken").asText();
    }

    private static byte[] minimalDocxBytes() throws IOException {
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try (ZipOutputStream zos = new ZipOutputStream(baos)) {
            zos.putNextEntry(new ZipEntry("word/document.xml"));
            zos.write("<w:document><w:body><w:p><w:r><w:t>Resume</w:t></w:r></w:p></w:body></w:document>"
                .getBytes(StandardCharsets.UTF_8));
            zos.closeEntry();
        }
        return baos.toByteArray();
    }

    private static byte[] minimalZipWithoutDocx() throws IOException {
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try (ZipOutputStream zos = new ZipOutputStream(baos)) {
            zos.putNextEntry(new ZipEntry("readme.txt"));
            zos.write("not a docx".getBytes(StandardCharsets.UTF_8));
            zos.closeEntry();
        }
        return baos.toByteArray();
    }
}

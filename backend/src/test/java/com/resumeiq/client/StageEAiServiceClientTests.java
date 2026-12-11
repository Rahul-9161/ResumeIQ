package com.resumeiq.client;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.common.AiServiceException;
import com.resumeiq.config.AiServiceConfig;
import com.resumeiq.config.AiServiceProperties;
import com.resumeiq.dto.AiFullAnalysisResponse;
import com.resumeiq.service.FileStorageService;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.WebClient;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class StageEAiServiceClientTests {

    private static final String VALID_JD =
        "We are seeking a Java Backend Developer with strong experience in Spring Boot, PostgreSQL, REST APIs, Docker, and Git.";

    private static final String VALID_RESPONSE_JSON = """
        {
          "overall_score": 82,
          "ats_score": {
            "total": 78,
            "keyword_match": 75,
            "format_score": 85,
            "section_score": 83
          },
          "semantic_score": 84.5,
          "skill_gap": {
            "matching": ["Docker", "Git", "Java", "PostgreSQL", "Spring Boot"],
            "missing": [],
            "additional": ["Python"],
            "match_rate": 1.0
          },
          "preferred_skills": {
            "preferred_skills": ["Kubernetes"],
            "matching": [],
            "missing": ["Kubernetes"]
          },
          "resume": {
            "full_name": "Rahul Yadav",
            "email": "rahul@example.com",
            "phone": "+91-9999999999",
            "summary": "Backend engineer",
            "skills": ["Java", "Spring Boot", "PostgreSQL", "Docker", "Git", "Python"],
            "experience": [],
            "education": [],
            "projects": [],
            "certifications": [],
            "raw_text": "Rahul Yadav Java Spring Boot"
          },
          "job": {
            "job_title": "Java Backend Developer",
            "required_skills": ["Docker", "Git", "Java", "PostgreSQL", "Spring Boot"],
            "preferred_skills": ["Kubernetes"],
            "certifications": [],
            "experience_level": "Senior",
            "experience_years": 5,
            "education_requirements": ["Bachelor's"],
            "employment_type": "Full-time"
          },
          "recommendations": [
            "Strong overall alignment across ATS keywords, section structure, and required technical skills."
          ]
        }
        """;

    private HttpServer server;

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.stop(0);
            server = null;
        }
    }

    @Test
    void analyzesPdfWithCorrectMultipartFieldsAndApiKeyHeader() throws Exception {
        AtomicReference<String> capturedApiKey = new AtomicReference<>();
        AtomicReference<String> capturedContentType = new AtomicReference<>();
        AtomicReference<String> capturedBody = new AtomicReference<>();

        server = startServer(200, VALID_RESPONSE_JSON, 0, (exchange, bodyBytes) -> {
            capturedApiKey.set(exchange.getRequestHeaders().getFirst("X-API-Key"));
            capturedContentType.set(exchange.getRequestHeaders().getFirst("Content-Type"));
            capturedBody.set(new String(bodyBytes, StandardCharsets.UTF_8));
        });

        AiServiceClient client = createClient("http://127.0.0.1:" + server.getAddress().getPort(), "secret-test-key", 5);
        byte[] pdfBytes = "%PDF-1.4\nSample PDF content".getBytes(StandardCharsets.UTF_8);

        AiFullAnalysisResponse response = client.analyzeFull(
            pdfBytes, "resume.pdf", FileStorageService.PDF_MIME, VALID_JD, "Java Backend Developer"
        );

        assertThat(capturedApiKey.get()).isEqualTo("secret-test-key");
        assertThat(capturedContentType.get()).startsWith("multipart/form-data");
        assertThat(capturedBody.get()).contains("name=\"file\"; filename=\"resume.pdf\"");
        assertThat(capturedBody.get()).contains("Content-Type: application/pdf");
        assertThat(capturedBody.get()).contains("name=\"job_description\"");
        assertThat(capturedBody.get()).contains(VALID_JD);
        assertThat(capturedBody.get()).contains("name=\"job_title\"");
        assertThat(capturedBody.get()).contains("Java Backend Developer");

        assertThat(response.overallScore()).isEqualTo(82);
        assertThat(response.atsScore().total()).isEqualTo(78);
        assertThat(response.atsScore().keywordMatch()).isEqualTo(75);
        assertThat(response.semanticScore()).isEqualTo(84.5);
        assertThat(response.skillGap().matching()).contains("Java", "Spring Boot");
        assertThat(response.skillGap().matchRate()).isEqualTo(1.0);
        assertThat(response.preferredSkills().missing()).containsExactly("Kubernetes");
        assertThat(response.resume().fullName()).isEqualTo("Rahul Yadav");
        assertThat(response.job().experienceYears()).isEqualTo(5);
        assertThat(response.recommendations()).hasSize(1);
    }

    @Test
    void analyzesDocxAndOmitsBlankOptionalJobTitle() throws Exception {
        AtomicReference<String> capturedBody = new AtomicReference<>();

        server = startServer(200, VALID_RESPONSE_JSON, 0, (exchange, bodyBytes) ->
            capturedBody.set(new String(bodyBytes, StandardCharsets.UTF_8))
        );

        AiServiceClient client = createClient("http://127.0.0.1:" + server.getAddress().getPort(), "secret-test-key", 5);
        byte[] docxBytes = new byte[]{'P', 'K', 3, 4, 1, 2, 3, 4};

        AiFullAnalysisResponse response = client.analyzeFull(
            docxBytes, "cv.docx", FileStorageService.DOCX_MIME, VALID_JD, "   "
        );

        assertThat(response.overallScore()).isEqualTo(82);
        assertThat(capturedBody.get()).contains("name=\"file\"; filename=\"cv.docx\"");
        assertThat(capturedBody.get()).contains(FileStorageService.DOCX_MIME);
        assertThat(capturedBody.get()).doesNotContain("name=\"job_title\"");
    }

    @Test
    void translatesHttp400_401_413_415_422_500WithoutLeakingPythonInternals() throws Exception {
        byte[] pdf = "%PDF-1.4\ncontent".getBytes(StandardCharsets.UTF_8);

        assertTranslatedError(400, "{\"detail\":\"Empty\"}", HttpStatus.BAD_REQUEST, pdf);
        assertTranslatedError(401, "{\"detail\":\"bad key\"}", HttpStatus.BAD_GATEWAY, pdf);
        assertTranslatedError(413, "{\"detail\":\"too large\"}", HttpStatus.PAYLOAD_TOO_LARGE, pdf);
        assertTranslatedError(415, "{\"detail\":\"bad mime\"}", HttpStatus.UNSUPPORTED_MEDIA_TYPE, pdf);
        assertTranslatedError(422, "{\"detail\":\"unextractable\"}", HttpStatus.UNPROCESSABLE_ENTITY, pdf);

        server = startServer(
            500,
            "{\"detail\":\"Traceback (most recent call last): File C:\\\\internal\\\\app.py\"}",
            0,
            null
        );
        AiServiceClient client = createClient("http://127.0.0.1:" + server.getAddress().getPort(), "super-secret-key", 5);
        assertThatThrownBy(() ->
            client.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> {
                AiServiceException aiEx = (AiServiceException) ex;
                assertThat(aiEx.getStatus()).isEqualTo(HttpStatus.BAD_GATEWAY);
                assertThat(aiEx.getMessage()).doesNotContain("Traceback");
                assertThat(aiEx.getMessage()).doesNotContain("C:\\internal");
                assertThat(aiEx.getMessage()).doesNotContain("super-secret-key");
            });
    }

    @Test
    void handlesMalformedAndIncompleteJsonResponsesSafely() throws Exception {
        byte[] pdf = "%PDF-1.4\ncontent".getBytes(StandardCharsets.UTF_8);

        server = startServer(200, "{not-valid-json", 0, null);
        AiServiceClient malformedClient = createClient(
            "http://127.0.0.1:" + server.getAddress().getPort(), "key", 5
        );
        assertThatThrownBy(() ->
            malformedClient.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> assertThat(((AiServiceException) ex).getStatus()).isEqualTo(HttpStatus.BAD_GATEWAY));

        tearDown();
        server = startServer(200, "{\"overall_score\": 50}", 0, null);
        AiServiceClient incompleteClient = createClient(
            "http://127.0.0.1:" + server.getAddress().getPort(), "key", 5
        );
        assertThatThrownBy(() ->
            incompleteClient.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> assertThat(((AiServiceException) ex).getStatus()).isEqualTo(HttpStatus.BAD_GATEWAY));
    }

    @Test
    void handlesConnectionRefusedAndTimeoutErrors() throws Exception {
        byte[] pdf = "%PDF-1.4\ncontent".getBytes(StandardCharsets.UTF_8);

        int closedPort;
        try (ServerSocket socket = new ServerSocket(0)) {
            closedPort = socket.getLocalPort();
        }
        AiServiceClient unavailableClient = createClient("http://127.0.0.1:" + closedPort, "key", 2);
        assertThatThrownBy(() ->
            unavailableClient.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> assertThat(((AiServiceException) ex).getStatus()).isEqualTo(HttpStatus.SERVICE_UNAVAILABLE));

        server = startServer(200, VALID_RESPONSE_JSON, 2500, null);
        AiServiceClient timeoutClient = createClient("http://127.0.0.1:" + server.getAddress().getPort(), "key", 1);
        assertThatThrownBy(() ->
            timeoutClient.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> assertThat(((AiServiceException) ex).getStatus()).isEqualTo(HttpStatus.GATEWAY_TIMEOUT));
    }

    private void assertTranslatedError(int pythonStatus, String responseBody, HttpStatus expectedStatus, byte[] pdf)
        throws Exception {
        tearDown();
        server = startServer(pythonStatus, responseBody, 0, null);
        AiServiceClient client = createClient("http://127.0.0.1:" + server.getAddress().getPort(), "key", 5);
        assertThatThrownBy(() ->
            client.analyzeFull(pdf, "r.pdf", FileStorageService.PDF_MIME, VALID_JD, null)
        )
            .isInstanceOf(AiServiceException.class)
            .satisfies(ex -> assertThat(((AiServiceException) ex).getStatus()).isEqualTo(expectedStatus));
    }

    private static AiServiceClient createClient(String baseUrl, String apiKey, int readTimeoutSec) {
        AiServiceProperties props = new AiServiceProperties();
        props.setBaseUrl(baseUrl);
        props.setApiKey(apiKey);
        props.getTimeout().setConnect(2);
        props.getTimeout().setRead(readTimeoutSec);

        WebClient webClient = new AiServiceConfig().aiServiceWebClient(props);
        return new AiServiceClient(webClient, props, new ObjectMapper());
    }

    @FunctionalInterface
    private interface RequestInspector {
        void inspect(com.sun.net.httpserver.HttpExchange exchange, byte[] requestBody);
    }

    private static HttpServer startServer(
        int statusCode,
        String responseBody,
        long delayMs,
        RequestInspector inspector
    ) throws IOException {
        HttpServer httpServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        httpServer.createContext("/api/v1/analyze/full", exchange -> {
            byte[] reqBytes = exchange.getRequestBody().readAllBytes();
            if (inspector != null) {
                inspector.inspect(exchange, reqBytes);
            }
            if (delayMs > 0) {
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                }
            }
            byte[] out = responseBody.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(statusCode, out.length);
            try (OutputStream os = exchange.getResponseBody()) {
                os.write(out);
            }
        });
        httpServer.start();
        return httpServer;
    }
}

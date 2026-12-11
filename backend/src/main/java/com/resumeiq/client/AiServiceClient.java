package com.resumeiq.client;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.common.AiServiceException;
import com.resumeiq.config.AiServiceProperties;
import com.resumeiq.dto.AiFullAnalysisResponse;
import io.netty.channel.ConnectTimeoutException;
import io.netty.handler.timeout.ReadTimeoutException;
import io.netty.handler.timeout.WriteTimeoutException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeoutException;

/**
 * HTTP client communicating exclusively from Spring Boot to the Python FastAPI AI service.
 * Translates FastAPI HTTP/network errors safely into {@link AiServiceException} without leaking
 * internal traces, paths, or service credentials.
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class AiServiceClient {

    private static final String ANALYZE_FULL_PATH = "/api/v1/analyze/full";
    private static final String API_KEY_HEADER = "X-API-Key";

    private final WebClient aiServiceWebClient;
    private final AiServiceProperties properties;
    private final ObjectMapper objectMapper;

    public AiFullAnalysisResponse analyzeFull(
        byte[] fileBytes,
        String filename,
        String contentType,
        String jobDescription,
        String jobTitle
    ) {
        if (fileBytes == null || fileBytes.length == 0) {
            throw new AiServiceException(HttpStatus.BAD_REQUEST, "Resume file content is empty");
        }
        String cleanedJd = jobDescription == null ? "" : jobDescription.trim();
        if (cleanedJd.length() < 50) {
            throw new AiServiceException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Job description must contain at least 50 non-whitespace characters"
            );
        }

        String safeFilename = (filename == null || filename.isBlank()) ? "resume.pdf" : filename;
        MediaType fileMediaType = resolveMediaType(contentType);

        MultipartBodyBuilder bodyBuilder = new MultipartBodyBuilder();
        ByteArrayResource fileResource = new ByteArrayResource(fileBytes) {
            @Override
            public String getFilename() {
                return safeFilename;
            }
        };
        bodyBuilder.part("file", fileResource).contentType(fileMediaType);
        bodyBuilder.part("job_description", cleanedJd);
        if (jobTitle != null && !jobTitle.isBlank()) {
            bodyBuilder.part("job_title", jobTitle.trim());
        }

        Duration totalGuardTimeout = Duration.ofSeconds(Math.max(1, properties.getTimeout().getRead()) + 2L);

        try {
            AiFullAnalysisResponse result = aiServiceWebClient.post()
                .uri(ANALYZE_FULL_PATH)
                .header(API_KEY_HEADER, properties.getApiKey())
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(BodyInserters.fromMultipartData(bodyBuilder.build()))
                .exchangeToMono(this::handleResponse)
                .block(totalGuardTimeout);

            if (result == null) {
                throw new AiServiceException(
                    HttpStatus.BAD_GATEWAY,
                    "AI service returned an empty analysis response"
                );
            }
            return result;
        } catch (AiServiceException ex) {
            throw ex;
        } catch (RuntimeException ex) {
            throw translateNetworkException(ex);
        }
    }

    private Mono<AiFullAnalysisResponse> handleResponse(ClientResponse response) {
        HttpStatusCode statusCode = response.statusCode();
        return response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .flatMap(body -> {
                if (statusCode.is2xxSuccessful()) {
                    return Mono.just(parseAndValidatePayload(body));
                }
                return Mono.error(translateHttpStatus(statusCode.value()));
            });
    }

    private AiFullAnalysisResponse parseAndValidatePayload(String body) {
        if (body == null || body.isBlank()) {
            throw new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "AI service returned an empty response body"
            );
        }
        try {
            AiFullAnalysisResponse parsed = objectMapper.readValue(body, AiFullAnalysisResponse.class);
            if (!isCompleteResponse(parsed)) {
                throw new AiServiceException(
                    HttpStatus.BAD_GATEWAY,
                    "Received an incomplete analysis payload from the AI service"
                );
            }
            return parsed;
        } catch (JsonProcessingException ex) {
            log.warn("Failed to parse FastAPI JSON response: {}", ex.getOriginalMessage());
            throw new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "Received a malformed JSON response from the AI service"
            );
        }
    }

    private static boolean isCompleteResponse(AiFullAnalysisResponse r) {
        return r != null
            && r.overallScore() != null
            && r.atsScore() != null
            && r.atsScore().total() != null
            && r.semanticScore() != null
            && r.skillGap() != null
            && r.preferredSkills() != null
            && r.resume() != null
            && r.job() != null
            && r.recommendations() != null;
    }

    private static AiServiceException translateHttpStatus(int status) {
        return switch (status) {
            case 400 -> new AiServiceException(
                HttpStatus.BAD_REQUEST,
                "Invalid analysis request or empty resume file"
            );
            case 401, 403 -> new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "AI service authentication failed (invalid service API key)"
            );
            case 413 -> new AiServiceException(
                HttpStatus.PAYLOAD_TOO_LARGE,
                "Uploaded resume exceeds the AI service maximum file size limit"
            );
            case 415 -> new AiServiceException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Unsupported resume file type or invalid file signature"
            );
            case 422 -> new AiServiceException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Resume text could not be extracted or job description failed validation"
            );
            case 500, 502, 503 -> new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "AI service encountered an internal error while analyzing the resume"
            );
            default -> new AiServiceException(
                HttpStatus.BAD_GATEWAY,
                "AI service returned unexpected status " + status
            );
        };
    }

    private static AiServiceException translateNetworkException(Throwable ex) {
        Throwable cursor = ex;
        while (cursor != null) {
            if (cursor instanceof ReadTimeoutException
                || cursor instanceof WriteTimeoutException
                || cursor instanceof ConnectTimeoutException
                || cursor instanceof TimeoutException
                || cursor instanceof SocketTimeoutException) {
                return new AiServiceException(
                    HttpStatus.GATEWAY_TIMEOUT,
                    "AI service request timed out before completing analysis",
                    ex
                );
            }
            if (cursor instanceof ConnectException) {
                return new AiServiceException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "AI service is currently unavailable",
                    ex
                );
            }
            cursor = cursor.getCause();
        }
        if (ex instanceof WebClientRequestException) {
            return new AiServiceException(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Unable to communicate with the AI service",
                ex
            );
        }
        return new AiServiceException(
            HttpStatus.BAD_GATEWAY,
            "Unexpected error communicating with the AI service",
            ex
        );
    }

    private static MediaType resolveMediaType(String contentType) {
        if (contentType == null || contentType.isBlank()) {
            return MediaType.APPLICATION_OCTET_STREAM;
        }
        try {
            return MediaType.parseMediaType(contentType);
        } catch (IllegalArgumentException ex) {
            return MediaType.APPLICATION_OCTET_STREAM;
        }
    }
}

package com.resumeiq.common;

import lombok.Getter;
import org.springframework.http.HttpStatus;

/**
 * Represents translated HTTP/network failures when calling the Python FastAPI AI service.
 * Ensures raw Python stack traces, paths, and credentials are never exposed to API callers.
 */
@Getter
public class AiServiceException extends RuntimeException {

    private final HttpStatus status;

    public AiServiceException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }

    public AiServiceException(HttpStatus status, String message, Throwable cause) {
        super(message, cause);
        this.status = status;
    }
}

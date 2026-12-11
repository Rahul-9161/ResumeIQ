package com.resumeiq.common;

import com.fasterxml.jackson.annotation.JsonInclude;

import java.time.LocalDateTime;
import java.util.Map;

/**
 * Standard API error response envelope.
 * Returned by the global exception handler for all error conditions.
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record ApiError(
    LocalDateTime timestamp,
    int status,
    String error,
    String message,
    String path,
    Map<String, String> validationErrors
) {
    public static ApiError of(int status, String error, String message, String path) {
        return new ApiError(LocalDateTime.now(), status, error, message, path, null);
    }

    public static ApiError withValidation(int status, String error, String message,
                                          String path, Map<String, String> validationErrors) {
        return new ApiError(LocalDateTime.now(), status, error, message, path, validationErrors);
    }
}

package com.resumeiq.common;

import lombok.Getter;
import org.springframework.http.HttpStatus;

/**
 * Thrown when an uploaded file fails size, extension, MIME, or magic-byte validation,
 * or cannot be stored/deleted safely.
 */
@Getter
public class FileValidationException extends RuntimeException {

    private final HttpStatus status;

    public FileValidationException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }
}

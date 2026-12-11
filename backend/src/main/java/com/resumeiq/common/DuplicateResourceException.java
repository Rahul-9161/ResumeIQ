package com.resumeiq.common;

/**
 * Thrown when attempting to create a resource that conflicts with existing state
 * (e.g., duplicate email registration). Mapped to HTTP 409 by {@link GlobalExceptionHandler}.
 */
public class DuplicateResourceException extends RuntimeException {

    public DuplicateResourceException(String message) {
        super(message);
    }
}

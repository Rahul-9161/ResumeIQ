package com.resumeiq.dto;

import com.resumeiq.entity.User;

import java.time.OffsetDateTime;
import java.util.UUID;

/**
 * Safe authentication response returning a JWT bearer token and non-sensitive user metadata.
 */
public record AuthResponse(
    String accessToken,
    String tokenType,
    long expiresIn,
    UserSummary user
) {
    public static AuthResponse of(String accessToken, long expiresIn, User user) {
        return new AuthResponse(
            accessToken,
            "Bearer",
            expiresIn,
            UserSummary.from(user)
        );
    }

    public record UserSummary(
        UUID id,
        String name,
        String email,
        String role,
        OffsetDateTime createdAt
    ) {
        public static UserSummary from(User user) {
            return new UserSummary(
                user.getId(),
                user.getName(),
                user.getEmail(),
                user.getRole(),
                user.getCreatedAt()
            );
        }
    }
}

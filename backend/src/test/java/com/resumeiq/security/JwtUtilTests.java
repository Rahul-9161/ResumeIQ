package com.resumeiq.security;

import io.jsonwebtoken.ExpiredJwtException;
import io.jsonwebtoken.JwtException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class JwtUtilTests {

    private JwtUtil jwtUtil;
    private UserDetails userDetails;

    @BeforeEach
    void setUp() {
        jwtUtil = new JwtUtil();
        ReflectionTestUtils.setField(
            jwtUtil,
            "secret",
            "test-secret-key-for-resumeiq-jwt-validation-must-exceed-256-bits"
        );
        ReflectionTestUtils.setField(jwtUtil, "expirationMs", 3_600_000L);
        ReflectionTestUtils.setField(jwtUtil, "refreshExpirationMs", 86_400_000L);

        userDetails = User.builder()
            .username("developer@resumeiq.com")
            .password("encoded-password")
            .authorities(List.of(new SimpleGrantedAuthority("ROLE_USER")))
            .build();
    }

    @Test
    void generatesAndValidatesValidToken() {
        String token = jwtUtil.generateToken(userDetails);

        assertThat(token).isNotBlank();
        assertThat(jwtUtil.extractUsername(token)).isEqualTo("developer@resumeiq.com");
        assertThat(jwtUtil.isTokenValid(token, userDetails)).isTrue();
    }

    @Test
    void rejectsTokenForDifferentUser() {
        String token = jwtUtil.generateToken(userDetails);
        UserDetails other = User.builder()
            .username("other@resumeiq.com")
            .password("encoded")
            .authorities(List.of(new SimpleGrantedAuthority("ROLE_USER")))
            .build();

        assertThat(jwtUtil.isTokenValid(token, other)).isFalse();
    }

    @Test
    void rejectsExpiredToken() {
        String expired = jwtUtil.generateToken(Map.of(), userDetails, -5_000L);

        assertThatThrownBy(() -> jwtUtil.isTokenValid(expired, userDetails))
            .isInstanceOf(ExpiredJwtException.class);
    }

    @Test
    void rejectsTamperedToken() {
        String token = jwtUtil.generateToken(userDetails);
        String tampered = token.substring(0, token.length() - 4) + "abcd";

        assertThatThrownBy(() -> jwtUtil.extractUsername(tampered))
            .isInstanceOf(JwtException.class);
    }
}

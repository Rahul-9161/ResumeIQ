package com.resumeiq.service;

import com.resumeiq.common.DuplicateResourceException;
import com.resumeiq.dto.AuthResponse;
import com.resumeiq.dto.LoginRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.User;
import com.resumeiq.repository.UserRepository;
import com.resumeiq.security.CustomUserDetailsService;
import com.resumeiq.security.JwtUtil;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Locale;

/**
 * Handles user registration, credential authentication, BCrypt password hashing,
 * and JWT issuance using the shared {@link JwtUtil}.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final AuthenticationManager authenticationManager;
    private final CustomUserDetailsService userDetailsService;
    private final JwtUtil jwtUtil;

    @Transactional
    public AuthResponse register(RegisterRequest request) {
        String normalizedEmail = request.email().trim().toLowerCase(Locale.ROOT);
        if (userRepository.existsByEmailIgnoreCase(normalizedEmail)) {
            throw new DuplicateResourceException("An account with this email already exists");
        }

        String[] nameParts = splitFullName(request.name());
        User user = User.builder()
            .email(normalizedEmail)
            .password(passwordEncoder.encode(request.password()))
            .firstName(nameParts[0])
            .lastName(nameParts[1])
            .role("USER")
            .active(true)
            .build();

        User saved = userRepository.save(user);
        UserDetails userDetails = userDetailsService.loadUserByUsername(saved.getEmail());
        String token = jwtUtil.generateToken(userDetails);

        log.info("Registered new user account id={}", saved.getId());
        return AuthResponse.of(token, jwtUtil.getExpirationMs(), saved);
    }

    @Transactional(readOnly = true)
    public AuthResponse login(LoginRequest request) {
        String normalizedEmail = request.email().trim().toLowerCase(Locale.ROOT);
        Authentication authentication = authenticationManager.authenticate(
            new UsernamePasswordAuthenticationToken(normalizedEmail, request.password())
        );

        User user = userRepository.findByEmailIgnoreCase(normalizedEmail)
            .orElseThrow(() -> new IllegalStateException("Authenticated user record missing"));

        UserDetails principal = (UserDetails) authentication.getPrincipal();
        String token = jwtUtil.generateToken(principal);

        log.info("User login succeeded id={}", user.getId());
        return AuthResponse.of(token, jwtUtil.getExpirationMs(), user);
    }

    private static String[] splitFullName(String rawName) {
        String cleaned = rawName.trim().replaceAll("\\s+", " ");
        int spaceIdx = cleaned.indexOf(' ');
        if (spaceIdx < 0) {
            return new String[]{truncate(cleaned, 100), ""};
        }
        String first = truncate(cleaned.substring(0, spaceIdx).trim(), 100);
        String last = truncate(cleaned.substring(spaceIdx + 1).trim(), 100);
        return new String[]{first, last};
    }

    private static String truncate(String value, int maxLen) {
        return value.length() <= maxLen ? value : value.substring(0, maxLen);
    }
}

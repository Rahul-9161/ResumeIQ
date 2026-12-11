package com.resumeiq.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.resumeiq.dto.LoginRequest;
import com.resumeiq.dto.RegisterRequest;
import com.resumeiq.entity.User;
import com.resumeiq.repository.UserRepository;
import com.resumeiq.security.CustomUserDetailsService;
import com.resumeiq.security.JwtUtil;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class StageCAuthIntegrationTests {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private PasswordEncoder passwordEncoder;

    @Autowired
    private JwtUtil jwtUtil;

    @Autowired
    private CustomUserDetailsService userDetailsService;

    @AfterEach
    void cleanup() {
        userRepository.deleteAll();
    }

    @Test
    void registerHashesPasswordIssuesJwtAndNeverExposesPassword() throws Exception {
        RegisterRequest req = new RegisterRequest(
            "Rahul Yadav",
            "Rahul.Yadav@Example.com",
            "StrongPass123!"
        );

        MvcResult result = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(req)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.accessToken").isNotEmpty())
            .andExpect(jsonPath("$.tokenType").value("Bearer"))
            .andExpect(jsonPath("$.expiresIn").isNumber())
            .andExpect(jsonPath("$.user.email").value("rahul.yadav@example.com"))
            .andExpect(jsonPath("$.user.name").value("Rahul Yadav"))
            .andExpect(jsonPath("$.user.password").doesNotExist())
            .andReturn();

        String body = result.getResponse().getContentAsString();
        assertThat(body).doesNotContain("StrongPass123!");

        User stored = userRepository.findByEmailIgnoreCase("rahul.yadav@example.com").orElseThrow();
        assertThat(stored.getPassword()).isNotEqualTo("StrongPass123!");
        assertThat(stored.getPassword()).startsWith("$2");
        assertThat(passwordEncoder.matches("StrongPass123!", stored.getPassword())).isTrue();

        JsonNode json = objectMapper.readTree(body);
        String token = json.get("accessToken").asText();
        UserDetails details = userDetailsService.loadUserByUsername(stored.getEmail());
        assertThat(jwtUtil.isTokenValid(token, details)).isTrue();
    }

    @Test
    void registerRejectsDuplicateEmailCaseInsensitivelyAndInvalidPayloads() throws Exception {
        RegisterRequest first = new RegisterRequest("Alice Smith", "alice@example.com", "Password123!");
        mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(first)))
            .andExpect(status().isCreated());

        RegisterRequest duplicate = new RegisterRequest("Alice Clone", "ALICE@Example.com", "OtherPass123!");
        mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(duplicate)))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.error").value("Conflict"));

        RegisterRequest invalid = new RegisterRequest("", "not-an-email", "short");
        mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(invalid)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.validationErrors.name").exists())
            .andExpect(jsonPath("$.validationErrors.email").exists())
            .andExpect(jsonPath("$.validationErrors.password").exists());
    }

    @Test
    void loginSucceedsAndRejectsWrongPasswordOrInactiveUser() throws Exception {
        RegisterRequest reg = new RegisterRequest("John Doe", "john@example.com", "SecretPass99!");
        mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(reg)))
            .andExpect(status().isCreated());

        // Valid login (mixed-case email)
        LoginRequest validLogin = new LoginRequest("JOHN@example.com", "SecretPass99!");
        MvcResult loginResult = mockMvc.perform(post("/api/v1/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(validLogin)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.accessToken").isNotEmpty())
            .andExpect(jsonPath("$.user.email").value("john@example.com"))
            .andExpect(jsonPath("$.user.password").doesNotExist())
            .andReturn();

        String validToken = objectMapper.readTree(loginResult.getResponse().getContentAsString())
            .get("accessToken").asText();

        // Wrong password -> 401
        LoginRequest wrongPass = new LoginRequest("john@example.com", "WrongPass99!");
        mockMvc.perform(post("/api/v1/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(wrongPass)))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401))
            .andExpect(jsonPath("$.message").value("Invalid email or password"));

        // Deactivate user -> login rejected AND previously issued JWT rejected
        User user = userRepository.findByEmailIgnoreCase("john@example.com").orElseThrow();
        user.setActive(false);
        userRepository.saveAndFlush(user);

        mockMvc.perform(post("/api/v1/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(validLogin)))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401))
            .andExpect(jsonPath("$.message").value("User account is inactive"));

        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer " + validToken))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401));
    }

    @Test
    void protectedEndpointAcceptsValidJwtAndRejectsMissingInvalidOrExpiredTokens() throws Exception {
        RegisterRequest reg = new RegisterRequest("Maya Patel", "maya@example.com", "MayaPass2026!");
        MvcResult regResult = mockMvc.perform(post("/api/v1/auth/register")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(reg)))
            .andExpect(status().isCreated())
            .andReturn();

        String validToken = objectMapper.readTree(regResult.getResponse().getContentAsString())
            .get("accessToken").asText();

        // Valid JWT passes JwtAuthenticationFilter & accesses protected GET /api/v1/resumes (200 OK)
        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer " + validToken))
            .andExpect(status().isOk());

        // Missing token -> 401 JSON
        mockMvc.perform(get("/api/v1/resumes"))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401));

        // Malformed / invalid token -> 401 JSON
        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer invalid.jwt.token"))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401));

        // Expired token -> 401 JSON
        UserDetails details = userDetailsService.loadUserByUsername("maya@example.com");
        String expiredToken = jwtUtil.generateToken(Map.of(), details, -5_000L);
        mockMvc.perform(get("/api/v1/resumes")
                .header("Authorization", "Bearer " + expiredToken))
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.status").value(401));
    }
}

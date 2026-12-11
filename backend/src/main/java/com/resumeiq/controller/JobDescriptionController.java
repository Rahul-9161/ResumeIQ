package com.resumeiq.controller;

import com.resumeiq.dto.JobDescriptionRequest;
import com.resumeiq.dto.JobDescriptionResponse;
import com.resumeiq.service.JobDescriptionService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.UUID;

/**
 * REST endpoints for managing user job descriptions.
 */
@RestController
@RequestMapping("/api/v1/jobs")
@RequiredArgsConstructor
@Tag(name = "Job Descriptions", description = "Job description CRUD endpoints")
public class JobDescriptionController {

    private final JobDescriptionService jobDescriptionService;

    @PostMapping
    @Operation(summary = "Create a job description")
    public ResponseEntity<JobDescriptionResponse> create(
        @Valid @RequestBody JobDescriptionRequest request,
        Authentication authentication
    ) {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(jobDescriptionService.create(request, authentication.getName()));
    }

    @GetMapping
    @Operation(summary = "List authenticated user's job descriptions")
    public ResponseEntity<List<JobDescriptionResponse>> list(Authentication authentication) {
        return ResponseEntity.ok(jobDescriptionService.listForUser(authentication.getName()));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Get a job description by ID")
    public ResponseEntity<JobDescriptionResponse> getById(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        return ResponseEntity.ok(jobDescriptionService.getForUser(id, authentication.getName()));
    }

    @PutMapping("/{id}")
    @Operation(summary = "Update a job description")
    public ResponseEntity<JobDescriptionResponse> update(
        @PathVariable UUID id,
        @Valid @RequestBody JobDescriptionRequest request,
        Authentication authentication
    ) {
        return ResponseEntity.ok(
            jobDescriptionService.updateForUser(id, request, authentication.getName())
        );
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Delete a job description")
    public ResponseEntity<Void> delete(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        jobDescriptionService.deleteForUser(id, authentication.getName());
        return ResponseEntity.noContent().build();
    }
}

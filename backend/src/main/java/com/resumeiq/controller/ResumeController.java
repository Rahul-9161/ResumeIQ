package com.resumeiq.controller;

import com.resumeiq.dto.ResumeResponse;
import com.resumeiq.service.ResumeService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;
import java.util.UUID;

/**
 * REST endpoints for uploading, listing, viewing, and deleting user resumes.
 */
@RestController
@RequestMapping("/api/v1/resumes")
@RequiredArgsConstructor
@Tag(name = "Resumes", description = "Resume upload and management endpoints")
public class ResumeController {

    private final ResumeService resumeService;

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @Operation(summary = "Upload a PDF or DOCX resume")
    public ResponseEntity<ResumeResponse> upload(
        @RequestParam("file") MultipartFile file,
        Authentication authentication
    ) {
        ResumeResponse created = resumeService.upload(file, authentication.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    @GetMapping
    @Operation(summary = "List authenticated user's resumes")
    public ResponseEntity<List<ResumeResponse>> list(Authentication authentication) {
        return ResponseEntity.ok(resumeService.listForUser(authentication.getName()));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Get resume metadata by ID")
    public ResponseEntity<ResumeResponse> getById(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        return ResponseEntity.ok(resumeService.getForUser(id, authentication.getName()));
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Delete a resume and its stored file")
    public ResponseEntity<Void> delete(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        resumeService.deleteForUser(id, authentication.getName());
        return ResponseEntity.noContent().build();
    }
}

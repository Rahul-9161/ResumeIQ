package com.resumeiq.controller;

import com.resumeiq.dto.AnalysisResponse;
import com.resumeiq.dto.AnalysisSummaryResponse;
import com.resumeiq.dto.CreateAnalysisRequest;
import com.resumeiq.dto.PagedResponse;
import com.resumeiq.service.AnalysisService;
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
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.UUID;

/**
 * REST endpoints for running ATS analyses and querying/deleting analysis history.
 */
@RestController
@RequestMapping("/api/v1/analyses")
@RequiredArgsConstructor
@Tag(name = "Analyses", description = "ATS analysis execution and history endpoints")
public class AnalysisController {

    private final AnalysisService analysisService;

    @PostMapping
    @Operation(summary = "Run a new ATS analysis and persist the result")
    public ResponseEntity<AnalysisResponse> create(
        @Valid @RequestBody CreateAnalysisRequest request,
        Authentication authentication
    ) {
        AnalysisResponse created = analysisService.runAnalysis(request, authentication.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    @GetMapping
    @Operation(summary = "List authenticated user's analysis history (paginated)")
    public ResponseEntity<PagedResponse<AnalysisSummaryResponse>> list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        Authentication authentication
    ) {
        return ResponseEntity.ok(analysisService.listForUser(authentication.getName(), page, size));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Retrieve a specific analysis result by ID")
    public ResponseEntity<AnalysisResponse> getById(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        return ResponseEntity.ok(analysisService.getForUser(id, authentication.getName()));
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Delete an analysis record")
    public ResponseEntity<Void> delete(
        @PathVariable UUID id,
        Authentication authentication
    ) {
        analysisService.deleteForUser(id, authentication.getName());
        return ResponseEntity.noContent().build();
    }
}

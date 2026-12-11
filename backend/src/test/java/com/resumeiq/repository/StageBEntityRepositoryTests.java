package com.resumeiq.repository;

import com.resumeiq.entity.Analysis;
import com.resumeiq.entity.JobDescription;
import com.resumeiq.entity.Resume;
import com.resumeiq.entity.User;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.test.context.ActiveProfiles;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@ActiveProfiles("test")
class StageBEntityRepositoryTests {

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private ResumeRepository resumeRepository;

    @Autowired
    private JobDescriptionRepository jobDescriptionRepository;

    @Autowired
    private AnalysisRepository analysisRepository;

    @AfterEach
    void cleanup() {
        analysisRepository.deleteAll();
        jobDescriptionRepository.deleteAll();
        resumeRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void userPersistenceEnforcesUniqueEmailAndSetsTimestamps() {
        User saved = userRepository.saveAndFlush(User.builder()
            .email("alice@example.com")
            .password("hashed-password")
            .firstName("Alice")
            .lastName("Smith")
            .build());

        assertThat(saved.getId()).isNotNull();
        assertThat(saved.getName()).isEqualTo("Alice Smith");
        assertThat(saved.getRole()).isEqualTo("USER");
        assertThat(saved.isActive()).isTrue();
        assertThat(saved.getCreatedAt()).isNotNull();
        assertThat(saved.getUpdatedAt()).isNotNull();

        assertThat(userRepository.findByEmailIgnoreCase("ALICE@EXAMPLE.COM")).isPresent();
        assertThat(userRepository.existsByEmailIgnoreCase("alice@example.com")).isTrue();

        assertThatThrownBy(() -> userRepository.saveAndFlush(User.builder()
            .email("alice@example.com")
            .password("other-hash")
            .firstName("Alice")
            .lastName("Clone")
            .build()))
            .isInstanceOf(DataIntegrityViolationException.class);
    }

    @Test
    void resumeAndJobOwnershipQueriesIsolateUsers() {
        User owner = saveUser("owner@example.com", "Owner", "User");
        User other = saveUser("other@example.com", "Other", "User");

        Resume resume = resumeRepository.saveAndFlush(Resume.builder()
            .user(owner)
            .originalFileName("resume.pdf")
            .storedFileName("uuid-1234.pdf")
            .fileType("application/pdf")
            .fileSize(42_000L)
            .storagePath("uploads/uuid-1234.pdf")
            .build());

        JobDescription job = jobDescriptionRepository.saveAndFlush(JobDescription.builder()
            .user(owner)
            .jobTitle("Java Backend Engineer")
            .description("Spring Boot, PostgreSQL, Docker, REST APIs")
            .build());

        assertThat(resumeRepository.findByIdAndUserId(resume.getId(), owner.getId())).isPresent();
        assertThat(resumeRepository.findByIdAndUserId(resume.getId(), other.getId())).isEmpty();

        assertThat(jobDescriptionRepository.findByIdAndUserId(job.getId(), owner.getId())).isPresent();
        assertThat(jobDescriptionRepository.findByIdAndUserId(job.getId(), other.getId())).isEmpty();
    }

    @Test
    void analysisPersistsJsonResultAndLoadsRelationsWithOpenInViewDisabled() {
        User owner = saveUser("analyst@example.com", "Rahul", "Yadav");
        User other = saveUser("stranger@example.com", "Jane", "Doe");

        Resume resume = resumeRepository.saveAndFlush(Resume.builder()
            .user(owner)
            .originalFileName("software_engineer.pdf")
            .storedFileName("safe-uuid-999.pdf")
            .fileType("application/pdf")
            .fileSize(55_120L)
            .storagePath("uploads/safe-uuid-999.pdf")
            .build());

        JobDescription job = jobDescriptionRepository.saveAndFlush(JobDescription.builder()
            .user(owner)
            .jobTitle("Senior Java Developer")
            .description("Required: Java, Spring Boot, PostgreSQL, Docker, Git.")
            .build());

        Map<String, Object> fastApiPayload = Map.of(
            "overall_score", 78,
            "ats_score", Map.of(
                "total", 74,
                "keyword_match", 68,
                "format_score", 85,
                "section_score", 83
            ),
            "semantic_score", 81.25,
            "skill_gap", Map.of(
                "matching", List.of("Java", "Spring Boot", "PostgreSQL"),
                "missing", List.of("Docker"),
                "additional", List.of("Python"),
                "match_rate", 0.75
            ),
            "recommendations", List.of("Highlight Docker container orchestration experience.")
        );

        Analysis saved = analysisRepository.saveAndFlush(Analysis.builder()
            .user(owner)
            .resume(resume)
            .jobDescription(job)
            .overallScore(78)
            .atsScore(74)
            .semanticScore(81.25)
            .analysisResult(fastApiPayload)
            .build());

        // Executed outside an enclosing Hibernate session (open-in-view=false):
        // @EntityGraph must eagerly load resume & jobDescription for controller mapping.
        Analysis loaded = analysisRepository.findByIdAndUserId(saved.getId(), owner.getId())
            .orElseThrow();

        assertThat(loaded.getOverallScore()).isEqualTo(78);
        assertThat(loaded.getAtsScore()).isEqualTo(74);
        assertThat(loaded.getSemanticScore()).isEqualTo(81.25);
        assertThat(loaded.getCreatedAt()).isNotNull();
        assertThat(loaded.getResume().getOriginalFileName()).isEqualTo("software_engineer.pdf");
        assertThat(loaded.getJobDescription().getJobTitle()).isEqualTo("Senior Java Developer");
        assertThat(loaded.getAnalysisResult()).containsEntry("overall_score", 78);
        assertThat(loaded.getAnalysisResult()).containsKey("skill_gap");

        assertThat(analysisRepository.findAllByUserIdOrderByCreatedAtDesc(owner.getId())).hasSize(1);
        assertThat(analysisRepository.findByIdAndUserId(saved.getId(), other.getId())).isEmpty();
    }

    private User saveUser(String email, String firstName, String lastName) {
        return userRepository.saveAndFlush(User.builder()
            .email(email)
            .password("bcrypt-hash")
            .firstName(firstName)
            .lastName(lastName)
            .build());
    }
}

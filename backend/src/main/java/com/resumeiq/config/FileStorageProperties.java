package com.resumeiq.config;

import lombok.Getter;
import lombok.Setter;
import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.List;

/**
 * Strongly typed binding for {@code file-storage.*} properties in application.yml.
 */
@ConfigurationProperties(prefix = "file-storage")
@Getter
@Setter
public class FileStorageProperties {

    private String uploadDir = "./uploads";
    private long maxFileSize = 10_485_760L;
    private List<String> allowedTypes = List.of(
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    );
}

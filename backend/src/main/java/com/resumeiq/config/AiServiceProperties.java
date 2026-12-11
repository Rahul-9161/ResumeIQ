package com.resumeiq.config;

import lombok.Getter;
import lombok.Setter;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Strongly typed binding for {@code ai-service.*} properties in application.yml.
 */
@ConfigurationProperties(prefix = "ai-service")
@Getter
@Setter
public class AiServiceProperties {

    private String baseUrl = "http://localhost:8000";
    private String apiKey = "";
    private Timeout timeout = new Timeout();

    @Getter
    @Setter
    public static class Timeout {
        private int connect = 5;
        private int read = 60;
    }
}

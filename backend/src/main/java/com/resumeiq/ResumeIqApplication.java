package com.resumeiq;

import org.springframework.beans.factory.config.BeanFactoryPostProcessor;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableAsync;

import java.util.TimeZone;

/**
 * ResumeIQ – AI Career Intelligence Platform
 * Main Spring Boot application entry point.
 */
@SpringBootApplication
@ConfigurationPropertiesScan
@EnableAsync
public class ResumeIqApplication {

    static {
        normalizeLegacyTimeZone();
    }

    public static void main(String[] args) {
        normalizeLegacyTimeZone();
        SpringApplication.run(ResumeIqApplication.class, args);
    }

    @Bean
    static BeanFactoryPostProcessor timeZoneNormalizer() {
        normalizeLegacyTimeZone();
        return beanFactory -> normalizeLegacyTimeZone();
    }

    private static void normalizeLegacyTimeZone() {
        // PostgreSQL 16 (Debian 13) rejects the deprecated JVM timezone alias "Asia/Calcutta" during JDBC handshake.
        if ("Asia/Calcutta".equals(TimeZone.getDefault().getID())) {
            System.setProperty("user.timezone", "Asia/Kolkata");
            TimeZone.setDefault(TimeZone.getTimeZone("Asia/Kolkata"));
        }
    }
}

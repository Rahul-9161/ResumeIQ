package com.resumeiq.service;

import com.resumeiq.common.FileValidationException;
import com.resumeiq.config.FileStorageProperties;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Validates and persists uploaded PDF/DOCX resume files outside public web directories
 * using UUID filenames, magic-byte inspection, MIME checks, and path-traversal guards.
 */
@Service
@Slf4j
public class FileStorageService {

    public static final String PDF_MIME = "application/pdf";
    public static final String DOCX_MIME =
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

    private static final byte[] PDF_MAGIC = {'%', 'P', 'D', 'F'};
    private static final String DOCX_REQUIRED_ENTRY = "word/document.xml";

    private final Path rootLocation;
    private final long maxFileSizeBytes;
    private final Set<String> allowedMimeTypes;

    public FileStorageService(FileStorageProperties properties) {
        this.rootLocation = Paths.get(properties.getUploadDir()).toAbsolutePath().normalize();
        this.maxFileSizeBytes = properties.getMaxFileSize();
        this.allowedMimeTypes = properties.getAllowedTypes().stream()
            .map(FileStorageService::normalizeMimeType)
            .collect(java.util.stream.Collectors.toUnmodifiableSet());
    }

    public StoredFile store(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new FileValidationException(HttpStatus.BAD_REQUEST, "Uploaded resume file is empty");
        }
        if (file.getSize() > maxFileSizeBytes) {
            throw new FileValidationException(
                HttpStatus.PAYLOAD_TOO_LARGE,
                "File size exceeds the maximum allowed limit"
            );
        }

        String safeOriginalName = sanitizeOriginalFilename(file.getOriginalFilename());
        String extension = extractExtension(safeOriginalName);
        if (!".pdf".equals(extension) && !".docx".equals(extension)) {
            throw new FileValidationException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Unsupported file extension. Only PDF and DOCX files are accepted"
            );
        }

        String contentType = normalizeMimeType(file.getContentType());
        if (!allowedMimeTypes.contains(contentType) || !mimeMatchesExtension(contentType, extension)) {
            throw new FileValidationException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Unsupported or mismatched Content-Type for uploaded resume"
            );
        }

        byte[] content;
        try {
            content = file.getBytes();
        } catch (IOException ex) {
            throw new FileValidationException(
                HttpStatus.BAD_REQUEST,
                "Unable to read uploaded resume file"
            );
        }

        if (content.length == 0) {
            throw new FileValidationException(HttpStatus.BAD_REQUEST, "Uploaded resume file is empty");
        }
        if (content.length > maxFileSizeBytes) {
            throw new FileValidationException(
                HttpStatus.PAYLOAD_TOO_LARGE,
                "File size exceeds the maximum allowed limit"
            );
        }

        validateMagicBytes(content, extension);

        String storedFileName = UUID.randomUUID() + extension;
        Path destination = resolveSafePath(storedFileName);

        try {
            Files.createDirectories(rootLocation);
            Files.write(destination, content);
        } catch (IOException ex) {
            log.error("Failed to persist uploaded file storedName={}", storedFileName, ex);
            throw new FileValidationException(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "Failed to store uploaded resume file"
            );
        }

        return new StoredFile(
            safeOriginalName,
            storedFileName,
            contentType,
            content.length,
            storedFileName
        );
    }

    public byte[] readBytes(String storedFileName) {
        if (storedFileName == null || storedFileName.isBlank()) {
            throw new FileValidationException(
                HttpStatus.NOT_FOUND,
                "Stored resume file could not be found"
            );
        }
        Path target = resolveSafePath(storedFileName);
        if (!Files.exists(target) || !Files.isRegularFile(target)) {
            throw new FileValidationException(
                HttpStatus.NOT_FOUND,
                "Stored resume file could not be found"
            );
        }
        try {
            return Files.readAllBytes(target);
        } catch (IOException ex) {
            log.error("Failed to read stored resume file={}", storedFileName, ex);
            throw new FileValidationException(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "Unable to read stored resume file"
            );
        }
    }

    public void deleteIfExists(String storedFileName) {
        if (storedFileName == null || storedFileName.isBlank()) {
            return;
        }
        Path target = resolveSafePath(storedFileName);
        try {
            Files.deleteIfExists(target);
        } catch (IOException ex) {
            log.warn("Could not delete stored resume file={}", storedFileName, ex);
        }
    }

    public Path resolveSafePath(String storedFileName) {
        Path normalized = rootLocation.resolve(storedFileName).normalize();
        if (!normalized.startsWith(rootLocation) || normalized.equals(rootLocation)) {
            throw new FileValidationException(HttpStatus.BAD_REQUEST, "Invalid storage path");
        }
        return normalized;
    }

    private static String sanitizeOriginalFilename(String rawFilename) {
        if (rawFilename == null || rawFilename.isBlank()) {
            throw new FileValidationException(HttpStatus.BAD_REQUEST, "Filename is required");
        }
        // Normalize Windows and POSIX separators before stripping directory segments
        String unixNormalized = rawFilename.replace('\\', '/');
        String baseName = Paths.get(unixNormalized).getFileName().toString().trim();
        if (baseName.isBlank() || baseName.contains("..")) {
            throw new FileValidationException(HttpStatus.BAD_REQUEST, "Invalid filename");
        }
        return baseName.length() <= 255 ? baseName : baseName.substring(baseName.length() - 255);
    }

    private static String extractExtension(String filename) {
        int dotIndex = filename.lastIndexOf('.');
        if (dotIndex < 0) {
            return "";
        }
        return filename.substring(dotIndex).toLowerCase(Locale.ROOT);
    }

    private static String normalizeMimeType(String rawContentType) {
        if (rawContentType == null) {
            return "";
        }
        int semiIdx = rawContentType.indexOf(';');
        String base = semiIdx >= 0 ? rawContentType.substring(0, semiIdx) : rawContentType;
        return base.trim().toLowerCase(Locale.ROOT);
    }

    private static boolean mimeMatchesExtension(String mimeType, String extension) {
        return (".pdf".equals(extension) && PDF_MIME.equals(mimeType))
            || (".docx".equals(extension) && DOCX_MIME.equals(mimeType));
    }

    private static void validateMagicBytes(byte[] content, String extension) {
        if (".pdf".equals(extension)) {
            if (!hasPdfMagic(content)) {
                throw new FileValidationException(
                    HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                    "File content does not match a valid PDF signature"
                );
            }
            return;
        }

        if (!hasDocxStructure(content)) {
            throw new FileValidationException(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "File content does not match a valid DOCX archive signature"
            );
        }
    }

    private static boolean hasPdfMagic(byte[] content) {
        if (content.length < PDF_MAGIC.length) {
            return false;
        }
        for (int i = 0; i < PDF_MAGIC.length; i++) {
            if (content[i] != PDF_MAGIC[i]) {
                return false;
            }
        }
        return true;
    }

    private static boolean hasDocxStructure(byte[] content) {
        if (content.length < 4 || content[0] != 'P' || content[1] != 'K') {
            return false;
        }
        try (ZipInputStream zis = new ZipInputStream(new ByteArrayInputStream(content))) {
            ZipEntry entry;
            while ((entry = zis.getNextEntry()) != null) {
                if (DOCX_REQUIRED_ENTRY.equals(entry.getName())) {
                    return true;
                }
            }
            return false;
        } catch (IOException ex) {
            return false;
        }
    }

    public record StoredFile(
        String originalFileName,
        String storedFileName,
        String fileType,
        long fileSize,
        String storagePath
    ) {
    }
}

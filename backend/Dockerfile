# ══════════════════════════════════════════════
# Stage 1: Build
# ══════════════════════════════════════════════
FROM maven:3.9-eclipse-temurin-17-alpine AS build
WORKDIR /app

# Cache dependencies separately from source
COPY pom.xml .
RUN mvn dependency:go-offline -q

COPY src ./src
RUN mvn package -DskipTests -q

# ══════════════════════════════════════════════
# Stage 2: Runtime
# ══════════════════════════════════════════════
FROM eclipse-temurin:17-jre-jammy AS runtime
WORKDIR /app

# Non-root user for security
RUN addgroup --system app && adduser --system --ingroup app app
RUN mkdir -p /app/uploads && chown app:app /app/uploads
USER app

COPY --from=build /app/target/*.jar app.jar

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8080/actuator/health || exit 1

ENTRYPOINT ["java", \
  "-Djava.security.egd=file:/dev/./urandom", \
  "-Dspring.profiles.active=${SPRING_PROFILES_ACTIVE:-prod}", \
  "-jar", "app.jar"]

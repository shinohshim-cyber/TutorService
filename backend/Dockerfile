FROM eclipse-temurin:21-jdk-jammy@sha256:d8f38a1b0dd10ea48bfdd161614157d29ef6154ca86371446dcd54cadcda8faf AS build
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
       openssl=3.0.2-0ubuntu1.31 libssl3=3.0.2-0ubuntu1.31 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY gradlew gradlew.bat build.gradle settings.gradle gradle.lockfile ./
COPY gradle ./gradle
RUN chmod +x gradlew
COPY src ./src
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon --refresh-dependencies bootJar

FROM eclipse-temurin:21-jre-jammy@sha256:a1f290685211bdddc1bae17d9de360807e6e2c21db84111d9420416786905e9c
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
       openssl=3.0.2-0ubuntu1.31 libssl3=3.0.2-0ubuntu1.31 \
    && rm -rf /var/lib/apt/lists/*
# No app/healthcheck invokes curl. Keep build-stage tools and Java CA/OpenSSL support.
RUN planned="$(LC_ALL=C apt-get -s purge curl libcurl4 | awk '/^Purg / {print $2}' | LC_ALL=C sort)" \
    && expected="$(printf 'curl\nlibcurl4')" \
    && test "$planned" = "$expected" \
    && DEBIAN_FRONTEND=noninteractive apt-get purge -y curl libcurl4 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build --chown=10001:10001 /app/build/libs/tutor-service-0.1.0.jar app.jar
COPY --chown=10001:10001 java-security.properties /app/java-security.properties
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-Djava.security.properties=/app/java-security.properties", "-XX:MaxRAMPercentage=70.0", "-jar", "/app/app.jar"]

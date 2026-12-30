FROM node:20-bookworm-slim AS front-build

WORKDIR /src
COPY front/package*.json ./
RUN npm ci
COPY front/ ./
RUN npm run build

FROM eclipse-temurin:17-jdk AS back-build
WORKDIR /src
COPY back/ ./
RUN sh ./gradlew --no-daemon bootJar

FROM caddy:2-alpine AS front
COPY --from=front-build /src/dist/microcrm/browser /app/front
COPY misc/docker/Caddyfile /etc/caddy/Caddyfile
USER 10001:10001
EXPOSE 8080

FROM eclipse-temurin:17-jre AS back
WORKDIR /app
COPY --from=back-build /src/build/libs/microcrm-0.0.1-SNAPSHOT.jar /app/microcrm.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/microcrm.jar"]




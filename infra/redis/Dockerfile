FROM redis:8-alpine@sha256:5af80107c1eeecb484a2269b80a26d12bfa6521787da4663bd9f19f60a163483
# Keep server8.12.0 and JSON/Search module binaries; patch only Alpine3.23 packages.
RUN apk add --no-cache --upgrade \
    busybox=1.37.0-r31 busybox-binsh=1.37.0-r31 ssl_client=1.37.0-r31 \
    libcrypto3=3.5.10-r0 libssl3=3.5.10-r0
USER redis

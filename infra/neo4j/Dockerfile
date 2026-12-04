FROM neo4j:5.26-community@sha256:0bf0ec1c55ca60ea3841fe33615921909b3dd355cd77c1f37ef121fb7192cc88
# Remove build-only headers; preserve the vendor entrypoint/user, JRE, server and runtime libraries.
RUN planned="$(LC_ALL=C apt-get -s purge libc6-dev linux-libc-dev | awk '/^Purg / {print $2}' | LC_ALL=C sort)" \
    && expected="$(printf 'libc6-dev\nlinux-libc-dev')" \
    && test "$planned" = "$expected" \
    && DEBIAN_FRONTEND=noninteractive apt-get purge -y libc6-dev linux-libc-dev \
    && rm -rf /var/lib/apt/lists/*

FROM --platform=$BUILDPLATFORM golang:1.27.4-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS gosu-build
ARG TARGETOS
ARG TARGETARCH
ENV CGO_ENABLED=0 GOTOOLCHAIN=local GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
# Official 1.20 source: commit 29b939aa5bd4dc588af765b8248f6e39150d2565.
# The release binary still embeds Go1.24.6, so rebuild the same source with patched Go.
ADD --checksum=sha256:207a2045e890d3ca3326027c5f585733085960b401a49dbc00e3bb628c054cf8 https://codeload.github.com/tianon/gosu/tar.gz/refs/tags/1.20 /tmp/gosu.tar.gz
RUN mkdir /src && tar -xzf /tmp/gosu.tar.gz --strip-components=1 -C /src
WORKDIR /src
RUN go mod download && go mod verify \
    && GOOS=$TARGETOS GOARCH=$TARGETARCH go build -mod=readonly -trimpath -buildvcs=false -o /out/gosu . \
    && go version -m /out/gosu

FROM pgvector/pgvector:0.8.7-pg17@sha256:b513c48566e4777cd3370451400000c78eda6a08131d68f4c31d4a76f27bd8fd AS final
COPY --from=gosu-build /out/gosu /usr/local/bin/gosu
RUN chmod 0755 /usr/local/bin/gosu && gosu --version \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --only-upgrade \
       libpam0g=1.5.2-6+deb12u3 libpam-modules=1.5.2-6+deb12u3 \
       libpam-modules-bin=1.5.2-6+deb12u3 libpam-runtime=1.5.2-6+deb12u3 \
       zlib1g=1:1.2.13.dfsg-1+deb12u1 \
    && rm -rf /var/lib/apt/lists/*
# GPG was used to build the signed base image; PostgreSQL/pgvector do not load SQLite.
RUN planned="$(LC_ALL=C apt-get -s purge gnupg gpg gpg-wks-client gpg-wks-server libsqlite3-0 | awk '/^Purg / {print $2}' | LC_ALL=C sort)" \
    && expected="$(printf 'gnupg\ngpg\ngpg-wks-client\ngpg-wks-server\nlibsqlite3-0')" \
    && test "$planned" = "$expected" \
    && DEBIAN_FRONTEND=noninteractive apt-get purge -y gnupg gpg gpg-wks-client gpg-wks-server libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/*

# Pinned MIPS-I R3000A cross-compiler image for tools/ps1_sdk/toolchain.py
# Build: docker build -t ps1-mips-sdk:24.04 tools/ps1_sdk
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends gcc-mipsel-linux-gnu binutils-mipsel-linux-gnu \
    && rm -rf /var/lib/apt/lists/*

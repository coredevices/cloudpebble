FROM python:3.12-slim-bookworm AS ycmd-builder

ARG PEBBLE_SDK_VERSION
ARG TARGETARCH
ARG NODE_VERSION=24.22.1

# Build dependencies for ycmd with clang-completer
RUN apt-get update && apt-get install -y \
  cmake build-essential libncurses-dev git \
  && rm -rf /var/lib/apt/lists/*

# Clone and build ycmd
RUN git clone https://github.com/ycm-core/ycmd.git /ycmd && \
  cd /ycmd && \
  git submodule update --init --recursive && \
  python3 build.py --clang-completer --force-sudo

# --- Runtime stage ---
FROM python:3.12-slim-bookworm

ARG PEBBLE_SDK_VERSION
ARG TARGETARCH
ARG NODE_VERSION=24.22.1

# Runtime deps
RUN apt-get update && apt-get install -y \
  libncurses6 curl git bzip2 \
  && rm -rf /var/lib/apt/lists/*

# Copy built ycmd from builder
COPY --from=ycmd-builder /ycmd /ycmd

# newlib headers from the SDK's own ARM toolchain (the C library the build compiles against).
# Headers only, so one arch's tarball serves both.
RUN mkdir -p /tmp/toolchain && \
  curl -Lf "https://sdk.repebble.com/releases/$PEBBLE_SDK_VERSION/toolchain-linux-x86_64.tar.gz" | \
  tar xz -C /tmp/toolchain --wildcards '*arm-none-eabi/arm-none-eabi/include/*' && \
  mv "$(dirname "$(find /tmp/toolchain -path '*/arm-none-eabi/arm-none-eabi/include/stdlib.h')")" /newlib && \
  rm -rf /tmp/toolchain && test -f /newlib/stdlib.h && test -f /newlib/locale.h

# Node.js 24.x (for pebble npm dependencies)
ENV NODE_VERSION=${NODE_VERSION} NPM_CONFIG_LOGLEVEL=info
RUN NODE_ARCH=$(case "$TARGETARCH" in arm64) echo arm64;; *) echo x64;; esac) && \
  curl -SLO "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-linux-$NODE_ARCH.tar.gz" \
  && curl -SLO "https://nodejs.org/dist/v$NODE_VERSION/SHASUMS256.txt" \
  && grep " node-v$NODE_VERSION-linux-$NODE_ARCH.tar.gz\$" SHASUMS256.txt | sha256sum -c - \
  && tar -xzf "node-v$NODE_VERSION-linux-$NODE_ARCH.tar.gz" -C /usr/local --strip-components=1 \
  && rm "node-v$NODE_VERSION-linux-$NODE_ARCH.tar.gz" SHASUMS256.txt

# Pebble SDK (for include headers only – must match the version used by the
# build system so that YCM sees headers for all supported platforms including
# gabbro and flint).
RUN SDK_INFO=$(curl -sf https://sdk.repebble.com/v1/files/sdk-core/$PEBBLE_SDK_VERSION) && \
  SDK_URL=$(echo "$SDK_INFO" | python3 -c "import sys,json; print(json.load(sys.stdin)['url'])") && \
  curl -Lf "$SDK_URL" -o /tmp/sdk.tar.gz && \
  mkdir -p /sdk3 && \
  tar xzf /tmp/sdk.tar.gz -C /sdk3 --strip-components=1 "sdk-core/" && \
  rm /tmp/sdk.tar.gz

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:$PATH"

# Python dependencies
ADD requirements.txt /tmp/requirements.txt
RUN uv pip install --system -r /tmp/requirements.txt

COPY . /code
WORKDIR /code

ENV YCMD_PEBBLE_SDK3=/sdk3/ \
  YCMD_STDLIB=/newlib/ \
  DEBUG=yes YCMD_PORT=80 YCMD_BINARY=/ycmd/ycmd/__main__.py \
  YCMD_DEFAULT_SETTINGS=/ycmd/ycmd/default_settings.json

ENV PATH="$PATH:/ycmd"

EXPOSE 80
CMD ["python", "proxy.py"]

# syntax=docker/dockerfile:1
# Uniform cleanroom template — identical for every task. All per-task variation lives in
# the agent-generated build.sh and the docs allowlist staged into the build context.
#
# The toolchain stage mirrors the published ProgramBench base image
# (programbench/*:task_cleanroom_v6, read from its image config). "No task-specific installs"
# is the rule; the official base still provisions a large generic toolchain, including a
# pre-fetched crate and Go module cache, because the solver runs with --network none.
#
# Build-context contract (assembled by the pipeline before `docker build`):
#   /  (context root)
#   ├── <upstream source tree>          # the acquired repo at the pinned commit
#   ├── taskgen-build.sh                # build agent output; MUST leave, under /src:
#   │       taskgen-out/executable            the gold binary
#   └── taskgen-docs/                   # docs rendered host-side: flat names, sections redacted
#
# The coverage-instrumented binary (if any) stays in the gold stage and never reaches the
# cleanroom — enforced here (it is simply not copied) and re-checked by the leakage scan.
# The official base is ubuntu:22.04, whose Python is 3.10. `branch_runner/`'s runner invokes
# `python3 -P`, which is 3.11+, and that runner is frozen — so 24.04 it is, which also matches
# the Python 3.12 the paper's A.1 states. Everything else below follows the official image.
ARG BASE=ubuntu:24.04@sha256:4fbb8e6a8395de5a7550b33509421a2bafbc0aab6c06ba2cef9ebffbc7092d90

# --- construction toolchain (Rust / Python / Go / C-C++), shared by build + cleanroom ---
FROM ${BASE} AS toolchain
# Rust lives under /usr/local, not /root: the solver runs as `agent` and cannot read root's home,
# so a Rust task would build gold as root and then be unsolvable.
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 LC_ALL=C.UTF-8 TZ=UTC \
    RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo \
    PATH=/usr/local/go/bin:/usr/local/cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# First list is the official base's; the second is this pipeline's own (host-side docs rendering
# and archive handling need them). Both are task-independent.
RUN apt-get update \
    && apt-get install -y curl wget git build-essential jq locales cmake sudo \
    && apt-get install -y --no-install-recommends less file diffutils xz-utils \
    && rm -rf /var/lib/apt/lists/*

RUN curl https://sh.rustup.rs -sSf | sh -s -- -y --default-toolchain 1.92.0 \
    && chmod -R a+rwX /usr/local/rustup /usr/local/cargo

RUN curl -fsSL https://dl.google.com/go/go1.21.0.linux-amd64.tar.gz -o /tmp/go.tgz \
    && tar -C /usr/local -xzf /tmp/go.tgz \
    && rm /tmp/go.tgz \
    && go version

RUN apt-get update && apt-get install -y python3 python3-pip python3-dev tmux \
    && rm -rf /var/lib/apt/lists/*
# The official base's pinned list, plus pytest-timeout: branch_runner/pytest.ini passes
# --timeout, and the native evaluator rewrites --timeout-method, so the plugin must exist.
RUN pip3 install --break-system-packages --no-cache-dir \
    exceptiongroup==1.3.1 execnet==2.1.2 iniconfig==2.3.0 libtmux==0.58.0 \
    packaging==26.2 pluggy==1.6.0 pygments==2.20.0 pytest==9.0.3 \
    pytest-dependency==0.6.1 pytest-xdist==3.8.0 setuptools==82.0.1 \
    tomli==2.4.1 typing-extensions==4.15.0 \
    pytest-timeout==2.4.0

RUN apt-get update && apt-get install -y --no-install-recommends \
        pkg-config \
        libncurses-dev \
        libtinfo-dev \
        zlib1g-dev \
        libssl-dev \
        libpcre2-dev \
        liblzma-dev \
        libreadline-dev \
        libsqlite3-dev \
        libcurl4-openssl-dev \
        libgit2-dev \
        libfmt-dev \
        libonig-dev \
    && rm -rf /var/lib/apt/lists/*

# Generic crate cache: the same list in every image, so it says nothing about any one target.
# Without it no Rust program with ordinary dependencies can be built under --network none.
RUN cargo init /tmp/_rust_cache && cd /tmp/_rust_cache \
    && cargo add \
        clap@=4.6.1 serde@=1.0.228 serde_json@=1.0.150 regex@=1.12.4 \
        anyhow@=1.0.102 tempfile@=3.27.0 log@=0.4.32 thiserror@=1.0.69 \
        rayon@=1.12.0 tokio@=1.52.3 chrono@=0.4.45 rand@=0.8.6 \
        itertools@=0.13.0 toml@=1.1.2 walkdir@=2.5.0 crossterm@=0.29.0 \
        lazy_static@=1.5.0 assert_cmd@=2.2.2 clap_complete@=4.6.5 \
        unicode-width@=0.2.2 ignore@=0.4.26 pretty_assertions@=1.4.1 \
        url@=2.5.8 indexmap@=2.14.0 libc@=0.2.186 once_cell@=1.21.4 \
        dirs@=6.0.0 criterion@=0.8.2 clap_mangen@=0.3.0 env_logger@=0.11.10 \
        predicates@=3.1.4 ratatui@=0.30.1 flate2@=1.1.9 serde_yaml@=0.9.34 \
        memchr@=2.8.1 bstr@=1.12.1 glob@=0.3.3 crossbeam-channel@=0.5.15 \
        base64@=0.22.1 git2@=0.21.0 colored@=3.1.1 \
    && cargo fetch \
    && rm -rf /tmp/_rust_cache \
    && chmod -R a+rwX /usr/local/cargo

# Seeding under GOTOOLCHAIN caches that toolchain in the module cache, so `go` can satisfy a
# newer `go.mod` directive offline. GOTOOLCHAIN stays unset afterwards, as in the official base.
ENV GOMODCACHE=/usr/local/go/mod-cache
RUN export GOTOOLCHAIN=go1.25.11 \
    && mkdir -p $GOMODCACHE /tmp/_go_cache && cd /tmp/_go_cache \
    && go mod init cache-seed \
    && go get \
        github.com/stretchr/testify@v1.11.1 \
        github.com/mattn/go-isatty@v0.0.22 \
        golang.org/x/sys@v0.46.0 \
        golang.org/x/term@v0.44.0 \
        gopkg.in/yaml.v3@v3.0.1 \
        github.com/spf13/cobra@v1.10.2 \
        github.com/mattn/go-runewidth@v0.0.24 \
        golang.org/x/tools@v0.45.0 \
        golang.org/x/mod@v0.37.0 \
        github.com/BurntSushi/toml@v1.6.0 \
        github.com/fatih/color@v1.19.0 \
        github.com/gdamore/tcell/v2@v2.13.10 \
        golang.org/x/sync@v0.21.0 \
        golang.org/x/text@v0.38.0 \
        golang.org/x/crypto@v0.53.0 \
        golang.org/x/net@v0.56.0 \
        github.com/google/go-cmp@v0.7.0 \
        github.com/sirupsen/logrus@v1.9.4 \
        github.com/google/uuid@v1.6.0 \
        github.com/spf13/pflag@v1.0.10 \
        github.com/spf13/afero@v1.15.0 \
    && rm -rf /tmp/_go_cache \
    && chmod -R a+rwX $GOMODCACHE

# --- gold stage: sees source, runs the agent build recipe, assembles /out ---------------
FROM toolchain AS gold
COPY . /src
WORKDIR /src
RUN chmod +x taskgen-build.sh && ./taskgen-build.sh
RUN test -x taskgen-out/executable || { echo "build.sh did not leave taskgen-out/executable"; exit 1; }
RUN mkdir -p /out/docs \
    && cp taskgen-out/executable /out/executable \
    # Run from the eval's own path, or a program printing argv[0] documents a path nothing uses.
    && install -D taskgen-out/executable /workspace/executable \
    && (/workspace/executable --help > /out/docs/help.txt 2>&1 || /workspace/executable -h > /out/docs/help.txt 2>&1 || true) \
    && rm -f /workspace/executable \
    # Naming and redaction happened on the host; this only moves the rendered directory in.
    && { [ ! -e taskgen-docs/help.txt ] || { echo "docs: help.txt is the binary's own output" >&2; exit 1; }; } \
    && cp -R taskgen-docs/. /out/docs/ \
    # The solver runs as a non-root user and has to be able to read what it was given.
    && chmod -R a+r /out/docs \
    && test -s /out/docs/help.txt

# --- cleanroom stage: source-free, only the gold binary + allowlisted docs --------------
FROM toolchain AS cleanroom
# Go, unlike cargo, cannot use its module cache offline out of the box: it wants the checksum
# database, a version list to pick a toolchain, and a proxy. Point all three at the local cache.
# Cleanroom stage only — the gold build has network and must resolve real dependencies.
ENV HOME=/home/agent PYTHONDONTWRITEBYTECODE=1 GOFLAGS=-mod=mod \
    GOSUMDB=off GOTOOLCHAIN=go1.25.11 GOPROXY=file:///usr/local/go/mod-cache/cache/download
# The sudo allowlist is the official base's: the solver may add packages to the shared caches,
# but only through a package manager, never as a general root shell.
RUN chmod 755 /root \
    && useradd -m -s /bin/bash agent \
    && echo 'agent ALL=(root) NOPASSWD: /usr/bin/apt-get, /usr/bin/apt, /usr/bin/dpkg, /usr/bin/pip3, /usr/bin/pip, /usr/local/go/bin/go, /usr/local/cargo/bin/cargo, /usr/bin/npm, /usr/bin/npx, /sbin/ldconfig' \
        >> /etc/sudoers.d/agent-packages \
    && mkdir -p /workspace && chown agent:agent /workspace \
    && git config --system --add safe.directory /workspace \
    && git config --system user.email "agent@localhost" \
    && git config --system user.name "ProgramBench Agent" \
    # HOME is set for the root RUN steps above too, so anything they cached under it lands
    # root-owned in the solver's home and breaks toolchains that want $HOME/.cache (go build).
    && chown -R agent:agent /home/agent
COPY --from=gold /out/docs/ /workspace/docs/
# root-owned, execute-only for the agent: runnable, never readable or copyable.
COPY --from=gold --chown=root:root --chmod=711 /out/executable /workspace/executable
WORKDIR /workspace

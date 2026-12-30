# scrapling-net as one container: the MCP server with the browsers it can escalate to.
# The server talks MCP over stdio.
#   docker build -t scrapling-net .
#   docker run -i --rm --shm-size=1g scrapling-net
FROM node:22-bookworm-slim AS act
RUN npm install -g agent-browser@0.41.0 \
 && cp "$(find /usr/local/lib/node_modules/agent-browser -type f -name "agent-browser-linux-$(node -p process.arch)" | head -n 1)" /agent-browser \
 && chmod 755 /agent-browser

FROM python:3.12-slim-bookworm

LABEL io.modelcontextprotocol.server.name="io.github.su-mi-ka/scrapling-net"

# Chromium's own sandbox needs privileges a container does not have.
# The container is the boundary here, so the flag is set for this image only.
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium ca-certificates fonts-noto-cjk \
 && rm -rf /var/lib/apt/lists/* \
 && echo 'export CHROMIUM_FLAGS="$CHROMIUM_FLAGS --no-sandbox"' > /etc/chromium.d/container \
 && pip install --no-cache-dir uv \
 && useradd --create-home --shell /bin/bash agent

COPY --from=act /agent-browser /usr/local/bin/agent-browser

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /opt/scrapling-net
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY scrapling_net ./scrapling_net
RUN uv sync --frozen --no-cache \
 && .venv/bin/python -m playwright install --with-deps chromium \
 && .venv/bin/python -m patchright install chromium \
 && rm -rf /var/lib/apt/lists/*

USER agent
WORKDIR /home/agent
RUN mkdir -p .scrapling_net
ENTRYPOINT ["/opt/scrapling-net/.venv/bin/scrapling-net-mcp"]

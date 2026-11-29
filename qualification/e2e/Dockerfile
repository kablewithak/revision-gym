FROM e2e-qualification:0.25.0 AS e2e_runtime
FROM python:3.12.10-slim-bookworm
WORKDIR /qualification
ENV E2E_TELEMETRY_DISABLED=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=e2e_runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=e2e_runtime /qualification/node_modules /qualification/node_modules
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY . .
RUN node --version && python --version && python -m pip check && ./node_modules/.bin/e2e list
CMD ["node", "runner.mjs"]

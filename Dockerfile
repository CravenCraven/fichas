# Stage 1: build the wheel. The build tools stay in this stage and
# never make it into the final image.
FROM python:3.12-slim AS build
WORKDIR /build
RUN pip install --no-cache-dir build
COPY pyproject.toml ./
COPY src ./src
RUN python -m build --wheel --outdir /dist

# Stage 2: the image that runs on the cluster. Only the installed wheel.
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
LABEL org.opencontainers.image.source=https://github.com/CravenCraven/fichas

# uid 1000 because the mp3s on the fsi-audio volume belong to 1000.
# A different uid can't read them.
RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin fichas

# Borrow the wheel from stage 1 just for this step, so the .whl file
# itself doesn't stay in the image.
RUN --mount=type=bind,from=build,source=/dist,target=/dist \
    pip install --no-cache-dir /dist/*.whl

USER fichas

# Documents the port. The Deployment's containerPort says the same thing.
EXPOSE 8000

# The `fichas` command from pyproject.toml. It starts uvicorn on PORT (8000).
ENTRYPOINT ["fichas"]

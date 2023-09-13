FROM python:3.10

WORKDIR /app

# Install poetry
ARG POETRY_VERSION=1.6.1
RUN pip install --upgrade pip && \
    pip install poetry==$POETRY_VERSION

# Install dependencies
COPY pyproject.toml poetry.lock ./
RUN poetry install --no-interaction --no-dev --no-ansi

# Copy source code and run app
COPY . .
CMD ["poetry", "run", "python", "-m", "yurnkbot"]
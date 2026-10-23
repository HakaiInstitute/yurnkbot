FROM python:3.10

WORKDIR /app

# Install poetry
ARG POETRY_VERSION=1.6.1
RUN python -m pip install --no-cache-dir "pip @ https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl#sha256=fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70"
RUN pip install poetry==$POETRY_VERSION

# Install dependencies
COPY pyproject.toml poetry.lock ./
RUN poetry install --no-interaction --no-dev --no-ansi

# Copy source code and run app
COPY . .
CMD ["poetry", "run", "python", "-m", "yurnkbot"]
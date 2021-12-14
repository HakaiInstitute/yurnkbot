FROM python:3.9

WORKDIR /app

# Install dependencies
COPY Pipfile .
COPY Pipfile.lock .
RUN pip install --upgrade pip && \
    pip install pipenv && \
    pipenv install --deploy --ignore-pipfile

# Copy source code and run app
COPY src .
CMD ["pipenv", "run", "python", "main.py"]
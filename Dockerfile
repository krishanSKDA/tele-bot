FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy project files
COPY pyproject.toml .
COPY uv.lock* .

# Install dependencies
RUN uv sync --frozen

# Copy app code
COPY . .

# Create uploads folder
RUN mkdir -p uploads

CMD ["uv", "run", "python", "-m", "app.main"]
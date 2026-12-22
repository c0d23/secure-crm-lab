FROM python:3.12-slim
WORKDIR /lab
COPY requirements.txt requirements-postgres.txt ./
RUN pip install --no-cache-dir -r requirements-postgres.txt
RUN useradd --create-home lab
COPY --chown=lab:lab app ./app
USER lab
EXPOSE 8000
CMD ["uvicorn", "app.main:from_environment", "--factory", "--host", "0.0.0.0", "--port", "8000"]

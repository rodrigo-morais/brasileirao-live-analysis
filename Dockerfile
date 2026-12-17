FROM python:3.12-slim
WORKDIR /app
COPY forecast.py .
COPY examples/ examples/
ENTRYPOINT ["python", "forecast.py"]
CMD ["examples/match_updates.csv", "--as-of", "2026-03-08T19:15:00Z"]

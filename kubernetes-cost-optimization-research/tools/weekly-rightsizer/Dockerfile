FROM python:3.12-slim
ENV ONE_REPORT_RESOURCE=cpu PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/tools/weekly-rightsizer
COPY experiments/one-report-google2019/resources.py experiments/one-report-google2019/policies.py experiments/one-report-google2019/trace.py /app/experiments/one-report-google2019/
COPY tools/weekly-rightsizer/weekly_rightsizer/ ./weekly_rightsizer/
USER 65532:65532
ENTRYPOINT ["python", "-m", "weekly_rightsizer"]

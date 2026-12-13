FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --create-home analyst && chown analyst /app
COPY --chown=analyst analytics_lab ./analytics_lab
COPY --chown=analyst config ./config
COPY --chown=analyst dashboard ./dashboard
COPY --chown=analyst .streamlit ./.streamlit
USER analyst
RUN python -m analytics_lab build
EXPOSE 8501
CMD ["python","-m","streamlit","run","dashboard/app.py","--server.address=0.0.0.0","--server.headless=true"]

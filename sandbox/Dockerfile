FROM python:3.12-slim
RUN pip install --no-cache-dir nbformat jupyter-client ipykernel numpy pandas matplotlib
RUN useradd -m -u 1000 sandbox
USER sandbox
WORKDIR /workspace
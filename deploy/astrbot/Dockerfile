FROM python:3.12-slim-bookworm
WORKDIR /opt/velora-qq
ENV HOME=/tmp TZ=Asia/Shanghai OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libmagic1 libgomp1 tzdata \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY start.py docker_worker.py local_guards.py ./
COPY astrbot_plugin_velora/main.py astrbot_plugin_velora/metadata.yaml astrbot_plugin_velora/_conf_schema.json \
     astrbot_plugin_velora/onebot.py astrbot_plugin_velora/club_gate.py astrbot_plugin_velora/velora.py ./astrbot_plugin_velora/
USER 10001:10001
ENTRYPOINT ["python", "-E", "-s", "-B", "-X", "utf8", "docker_worker.py"]

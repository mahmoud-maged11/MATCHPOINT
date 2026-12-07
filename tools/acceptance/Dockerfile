FROM python:3.12-slim
WORKDIR /workspace
COPY tools/acceptance/requirements.txt /tmp/acceptance-requirements.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r /tmp/acceptance-requirements.txt \
    && rm -f /tmp/acceptance-requirements.txt
ENTRYPOINT ["/usr/local/bin/python"]

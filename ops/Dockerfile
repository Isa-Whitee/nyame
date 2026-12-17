FROM nyame-local:base
USER root
COPY ops/requirements.txt /tmp/worker.txt
RUN pip install -r /tmp/worker.txt
USER nyame

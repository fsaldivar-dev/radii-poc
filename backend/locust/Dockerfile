# Locust image for Radii POC perf suite (REQ-0051).
# Inherits from upstream locust and adds the backend source on PYTHONPATH so
# the load script can import ``quoting.tests.fixtures.json_generator``.
FROM locustio/locust:2.31.5

USER root

# The compose file mounts the backend source at /mnt/locust/backend; the
# locustfile already inserts that path at import time, but we set
# PYTHONPATH explicitly for users who run the image standalone.
ENV PYTHONPATH=/mnt/locust/backend:/app

USER locust
WORKDIR /mnt/locust

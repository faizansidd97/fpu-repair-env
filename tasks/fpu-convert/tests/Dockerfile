# Verifier image for fpu-convert: the same tools as the agent image, plus the grader.
# Harbor copies the declared artifact (/workspace/rtl) into this box before grading.
FROM ubuntu:24.04@sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends iverilog yosys python3 \
 && rm -rf /var/lib/apt/lists/*

COPY test.sh grade.py fpref.py tb_double_to_float.v tb_int_to_float.v /tests/
RUN chmod 0755 /tests && chmod 0644 /tests/* && chmod 0755 /tests/test.sh \
 && mkdir -p /workspace /logs/verifier
WORKDIR /workspace

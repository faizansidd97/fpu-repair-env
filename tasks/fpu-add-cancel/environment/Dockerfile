# Agent environment for fpu-add-cancel: Ubuntu 24.04 with Icarus Verilog, Verilator and Yosys.
# tmux and asciinema are for terminal agents (Harbor terminus-2), which drive the box through
# tmux; the box has no network, so they cannot be installed at run time.
FROM ubuntu:24.04@sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      iverilog verilator yosys python3 make ca-certificates \
      tmux asciinema \
 && rm -rf /var/lib/apt/lists/*

COPY workspace/ /workspace/
RUN chown -R ubuntu:ubuntu /workspace
USER ubuntu
WORKDIR /workspace

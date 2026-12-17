#!/bin/bash
# Verifier entry point (separate verifier box). The reward is written by grade.py.
set -u
mkdir -p /logs/verifier
python3 /tests/grade.py

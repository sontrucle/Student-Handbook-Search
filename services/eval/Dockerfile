FROM python:3.12-slim
RUN pip install --no-cache-dir pyyaml
WORKDIR /
COPY services/eval/run_eval.py /run_eval.py
CMD ["python", "/run_eval.py", "--cases", "/eval/questions.yaml", "--out", "/eval/results"]

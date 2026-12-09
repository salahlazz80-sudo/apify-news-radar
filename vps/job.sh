#!/bin/bash
# job 7: llama-cpp-python in a venv + start local server for Dis-Chem v3
echo "=== START $(date) ==="
cd /opt/llm
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-venv python3-dev build-essential cmake >/dev/null 2>&1
[ -x venv/bin/python ] || python3 -m venv venv
venv/bin/pip install -q --upgrade pip >/dev/null 2>&1
CMAKE_ARGS="-DGGML_NATIVE=ON" venv/bin/pip install -q "llama-cpp-python[server]" 2>&1 | tail -3
venv/bin/python -c "import llama_cpp; print('llama_cpp', llama_cpp.__version__)"
pkill -f llama_cpp.server; sleep 1
setsid nohup venv/bin/python -m llama_cpp.server --model /opt/llm/qwen3b.gguf --n_ctx 4096 --n_threads 4 --host 127.0.0.1 --port 8081 > /opt/llm/server.log 2>&1 < /dev/null &
sleep 60
curl -s -m 240 http://127.0.0.1:8081/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"local","messages":[{"role":"user","content":"Return JSON {\"ok\":true}"}],"response_format":{"type":"json_object"},"max_tokens":20}' | head -c 300; echo
tail -3 /opt/llm/server.log
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.

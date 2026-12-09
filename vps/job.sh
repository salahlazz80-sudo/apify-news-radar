#!/bin/bash
# job 6: install llama.cpp server (release asset, fallback pip) and start it for Dis-Chem v3
echo "=== START $(date) ==="
cd /opt/llm
curl -fsSL https://api.github.com/repos/ggml-org/llama.cpp/releases/latest -o rel.json
grep -o '"browser_download_url": *"[^"]*"' rel.json | grep -i ubuntu | head -8
URL=$(grep -o 'https://[^"]*' rel.json | grep -i 'ubuntu' | grep -i 'x64' | grep -viE 'vulkan|cuda|rocm|sycl|openvino|kleidi' | head -1)
echo "asset: $URL"
if [ -n "$URL" ]; then
  rm -rf llx bin; mkdir -p llx bin
  curl -fsSL -o asset "$URL"
  case "$URL" in *.zip) unzip -q -o asset -d llx;; *) tar -xzf asset -C llx;; esac
  S=$(find llx -name llama-server -type f | head -1); echo "server: $S"
  [ -n "$S" ] && cp -r "$(dirname "$S")"/* bin/
fi
if [ ! -x bin/llama-server ]; then
  echo "fallback: pip llama-cpp-python"
  apt-get install -y -qq build-essential cmake >/dev/null 2>&1
  pip install --break-system-packages -q "llama-cpp-python[server]" 2>&1 | tail -2
fi
pkill -f llama-server; pkill -f llama_cpp.server; sleep 1
if [ -x bin/llama-server ]; then
  cd /opt/llm/bin && LD_LIBRARY_PATH=/opt/llm/bin setsid nohup ./llama-server -m /opt/llm/qwen3b.gguf -c 4096 -t 4 --host 127.0.0.1 --port 8081 > /opt/llm/server.log 2>&1 < /dev/null &
else
  setsid nohup python3 -m llama_cpp.server --model /opt/llm/qwen3b.gguf --n_ctx 4096 --n_threads 4 --host 127.0.0.1 --port 8081 > /opt/llm/server.log 2>&1 < /dev/null &
fi
sleep 45
curl -s -m 180 http://127.0.0.1:8081/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"local","messages":[{"role":"user","content":"Return JSON {\"ok\":true}"}],"response_format":{"type":"json_object"},"max_tokens":20}' | head -c 300; echo
tail -4 /opt/llm/server.log
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.

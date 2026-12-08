# LHC-Guide – WSDM 2027 Agentic Search Cup

- **Image tag:** `lhc-guide:cpu`
- **Method path:** `algorithms/methods/lhc_guide.py`
- **Build command:** `docker build --platform linux/amd64 -f docker/Dockerfile.algorithm -t lhc-guide:cpu .`
- **Extra models / data:** none beyond the starter-kit template (BAAI/bge-small-en-v1.5 is downloaded by the unchanged template Dockerfile; not used by this method).

## Method
1. BM25 over the public trajectory corpus of the current domain, query = task goal (weighted x2) + initial observation; ties broken toward shorter trajectories. Top-3 trajectories are shown as compact numbered action sequences with short returns.
2. A short domain playbook (ALFWorld / WebShop / HotpotQA) is prepended.
3. Live notes computed only from the current episode history: repeated actions, invalid actions, no-effect actions, places already visited (ALFWorld), and a reminder to finish when the action budget runs low.
`task_id` is never used to solve a task (only to exclude the identical trajectory, as in the baselines). No external data, no API keys.

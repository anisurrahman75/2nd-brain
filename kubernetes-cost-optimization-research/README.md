# Workload forecasting for Kubernetes cost optimization

The paper asks whether pod traffic improves forecasts of when a workload needs CPU and memory. On configurable weekly and monthly schedules, which can run together, the proposed agent will identify underused workloads, recommend time windows to raise, hold or reduce requests, and revisit the previous report against actual demand. The [paper draft](paper/draft.md) defines the algorithm and evaluation. The current prototype has three pieces.

| Component | What runs |
| --- | --- |
| Go collector | A read-only Kubernetes Deployment samples node and pod CPU, memory and network counters from authenticated kubelet summary endpoints every 60 seconds. It keeps 35 days of snapshots on a PVC. |
| Research runner | A local cron job exports lab snapshots every six hours, analyzes 7-, 10- and 30-day windows, and prepares separate local metrics and aggregate manuscript inputs. CPU and memory candidates are preliminary screening results. |
| Paper Orchestra | The runner feeds the project draft and experiment log into a pinned Paper Orchestra checkout to produce LaTeX and a manuscript. A usable model credential is required. |

Run `make help` for the available commands. Start agent work in [AGENTS.md](AGENTS.md). Browse the [research index](research/README.md), [dataset catalog](data/README.md), [experiments](experiments/README.md), and [roadmap](research/roadmap.md).

## Local evidence

- The collection lab is configured for the dedicated `kind-cost-research` context. It generates synthetic HTTP traffic.
- Run `./run-research.sh` to refresh `.state/latest/report.json` and `.state/latest/materials/experimental_log.md`.
- Run `make routing-lab` to repeat the separate two-node routing comparison. Results are stored in `.state/routing-result.md`. Each condition sends 100 requests, including a same-zone endpoint failure followed by convergence. Logical zones and response-body bytes are used in this first calibration.
- The CODEF public worker CPU backtest and exact result can be reproduced using the following commands.

```bash
mkdir -p data/codef/19005332/raw
curl -fL https://zenodo.org/api/records/19005332/files/edge-cloud-infrastructure-codef.tgz/content \
  -o data/codef/19005332/raw/codef.tgz
printf '%s\n' 'd5c3fb5b1d1ad187f92e84dd82433e52  data/codef/19005332/raw/codef.tgz' | md5sum -c -
python3 experiments/codef-cpu/backtest.py data/codef/19005332/raw/codef.tgz
```

The next experiment aligns per-pod receive/transmit rates with container CPU and working set over time. The existing six-hour analysis produces retrospective evidence. Each operator report will archive its own schedule and revisit errors from completed reports of the same cadence. A complete 30-day training window and seven-day holdout exceed the 35-day rolling retention, so preserve dated raw exports for evaluation. The current runner streams snapshots into the analyzer and keeps its summaries. Longitudinal replay needs a separate retained copy of the timestamped input.

## Recreate the continuous lab

The setup below assumes Linux amd64, Go 1.26, Docker, kind, kubectl and Python 3. Run from this directory.

Build the executable with `make collector`. It lives beside its source at `collector/collector`. Create a fresh kubeconfig on the VM and point cron to the absolute path of the root run-research.sh.

```bash
mkdir -p .state
kind create cluster --name cost-research --kubeconfig "$PWD/.state/kubeconfig"
make image
docker pull --platform=linux/amd64 busybox:1.36
kind load docker-image --name cost-research k8s-cost-research:local
docker save --platform=linux/amd64 busybox:1.36 -o .state/busybox.tar
kind load image-archive --name cost-research .state/busybox.tar
kubectl --kubeconfig .state/kubeconfig apply -f collector/deploy/collector.yaml -f experiments/collection-lab/workloads.yaml
kubectl --kubeconfig .state/kubeconfig -n cost-research patch deployment collector --type=json \
  -p '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"-lab-kubelet-insecure"}]'
kubectl --kubeconfig .state/kubeconfig -n cost-research rollout status deployment/collector
./run-research.sh
```

The Kind-specific flag accepts self-signed kubelet serving certificates on the isolated lab network. The base manifest requires valid kubelet certificates. For another cluster, configure a trusted kubelet CA with `-kubelet-ca`, verify access to the kubelet endpoints and size the PVC for the cluster. Scheduled analysis and snapshots contain different levels of detail. The JSON report includes workload identifiers. The manuscript evidence uses aggregate lab values.

During the original setup the existing crontab was preserved and a job marked `# k8s-cost-research` was added to run `./run-research.sh --scheduled` at minute 17 every six hours. Its log is `.state/cron.log`. At setup the continuous lab Docker node had the `unless-stopped` restart policy. Remove the marked cron entry to pause analysis. To pause the lab, stop the dedicated Kind node container. Its snapshots are on the existing PVC.

## Paper Orchestra

Paper Orchestra is a manuscript-writing pipeline. It consumes experiment logs, synthesizes related work and generates LaTeX. The collector and experiment scripts produce the measurements. [Paper Orchestra repository](https://github.com/google-research/paper-orchestra)

The checkout used here is `d9bae997e793a015ed38bb1605be9eb58c00284f`. To recreate it, clone the upstream repository into `.state/paper-orchestra`, check out that revision, create `.state/venv` and install its `requirements.txt` there. Remove the `print(f"Using S2 API Key: {S2_API_KEY}")` line in `utils/scholar_utils.py` before supplying a Semantic Scholar credential. The local checkout already has this change. The ICLR template is used as a working manuscript format. The target venue remains open.

Set the model and its provider credential in a local `.state/paper.env` with file permissions `0600`. Use `PAPER_WRITER_MODEL` with `GEMINI_API_KEY`, authenticated Vertex AI project and location, or `OPENAI_API_KEY`, matched to the chosen model. Semantic Scholar credentials can be provided as `SEMANTIC_SCHOLAR_API_KEY`. The upstream runner uses `pdflatex` and `bibtex`. The template compiled through Paper Orchestra's compiler helper on this host using the project-local TeX setup.

Run `./run-research.sh --paper` for one manuscript pass. For unattended runs, add `PAPER_AUTO=1` to that local environment file. The scheduler attempts one manuscript per 7-, 10- and 30-day observation milestone once that window reaches 90% snapshot coverage. It records each attempt before invoking the remote APIs. Review the LaTeX, citations and quantitative claims before using a generated manuscript. Outputs stay in `.state/runs/`.

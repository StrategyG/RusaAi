# RusaAi Mode Flow VPS 1.11 / APK 3.48 candidate

A **dedicated, owner-controlled Linux VM** (Google Compute Engine or an
equivalent provider). This is not a free Colab notebook, remote-control
tunnel, automatic Google login, or a claim that a VPS was provisioned.
Google account sign-in and VM creation are performed once by the owner
in the official Google Cloud console. The service thereafter needs no
Google user token, password, paid inference API, browser, or notebook Run.
If the VM is stopped by the provider, the OS cannot restart it; owner
must start the VM in its provider console. No hidden cloud spend.

## Data and network

    Android (explicit payload preview, origin-scoped encrypted token)
       -> HTTPS Caddy (certificate + pairing gate)
       -> 127.0.0.1:8787 controller
       -> 127.0.0.1:8790 CPU GGUF worker

Worker starts after boot, loads and checks pinned GGUF and performs a
real startup inference before heartbeat. Controller only accepts that
fixed localhost worker. No external model API, generic command execution,
MCP, third-party tool, browser access, or scheduled user task is enabled.
Failure expires ONLINE after 45s; systemd restarts failed processes
without replaying chat. Android 3.48 understands runtime=vps, doesn't
need the six-digit Colab code, and checks authenticated status during
pairing; old 3.47 works on the wire but displays legacy Colab guidance.
Cloud chat necessarily leaves the phone when explicitly approved.
The worker does not persist chat. Explicit project synchronization
stores project names and notes in the private controller state file.
Use encrypted disk, restrict backup readers, and disable core dumps and
access logs. Neither Google nor any AI API token is stored by RusaAi.

**Important:** Initial enrollment is allowed only via an authenticated
owner VPN peer; the Caddy upstream header is never trusted from a public
client. IP alone is not identity. Do not set this to public/shared NAT,
a subnet, 0.0.0.0/0, or a proxy IP. A private authenticated WireGuard
or other owner-managed VPN is a prerequisite; pin its exact peer IP.
After the first binding, no second device can claim the server without an
explicit offline owner reset. Use the VM's local loopback service only;
do not expose 8787/8790 on a VPC or public firewall, or enable remote
setup, legacy browser pairing, SSE query tokens, or reset endpoints.
The existing public deployment branch is not changed.

## Owner installation (candidate; **not executed on a real VPS**)

1. [Google Compute Engine console](https://console.cloud.google.com/compute/instances):
   sign in normally, select your own project/VM and confirm region/cost/
   permissions. [Google official VM guide](https://docs.cloud.google.com/compute/docs/create-linux-vm-instance).
   Recommend Linux x86_64, 8 GiB RAM, 2–4 vCPU, 25 GiB disk as a starting
   **estimate**, not free tier or guaranteed performance. Do not authorize
   billing, reserve IPs, or create resources merely by installing the code.
2. Establish private VPN and confirm exact source peer IP on the VM.
   Use official distro Caddy, Python 3.10+, venv, build-essential, cmake,
   python3-dev. Use a domain you own whose DNS and TLS certificate can
   be verified. Caddy handles HTTPS per [official
   docs](https://caddyserver.com/docs/automatic-https); never switch to cleartext
   for actual APK. Restrict SSH to owner/IAP as appropriate. Open only
   required HTTPS/ACME and VPN ports. Test private-owner access.
3. Put reviewed candidate source in /opt/rusaai as root-owned read-only
   for the services; create dedicated unprivileged system accounts
   rusaai-plane and rusaai-worker. The app code never runs as root.
   Build environment without inheriting arbitrary compiler settings:

       cd /opt/rusaai
       python3 -m venv .venv
       CC=gcc CXX=g++ CMAKE_BUILD_PARALLEL_LEVEL=2 CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_CUDA=OFF" \
         .venv/bin/python -m pip install --no-binary=llama-cpp-python \
           -r mode-flow-control-plane/vps/requirements-vps.txt
       .venv/bin/python -c 'import llama_cpp; print(llama_cpp.__version__)'

   Pin model using Qwen official publisher file and checksum:
   [file and SHA256](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/6dd44a1/qwen2.5-0.5b-instruct-q4_k_m.gguf).

       mkdir -p models
       curl -fL -o models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
         https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/6dd44a1/qwen2.5-0.5b-instruct-q4_k_m.gguf
       echo '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db  models/qwen2.5-0.5b-instruct-q4_k_m.gguf' | sha256sum -c -

   Owner should review dependency provenance and transitive lock before
   any production release; pinning the direct package alone isn't a
   reproducible supply chain.
4. Make /etc/rusaai mode 0700 root. Generate **two different** local
   high-entropy tokens using Python secrets.token_urlsafe(32), never send
   them to chat or source control. Copy example env files to root-owned
   mode-0600 files plane.env, worker.env, caddy.env; replace placeholders:
   same worker token in plane/worker, different enrollment token in
   plane/Caddy. Set private VPN peer and owned domain only in caddy.env.
   Service manager loads env root-side. No worker/plane cloud IAM service
   account permissions are needed; deny their network egress including
   metadata, and verify systemd IPAddressDeny works on target Linux.
   Copy Caddyfile to /etc/caddy/Caddyfile and add a Caddy systemd drop-in
   [Service] EnvironmentFile=/etc/rusaai/caddy.env; Caddy admin API is disabled by the candidate Caddyfile; use owner-controlled
   service restart, not public reload. No public debug/admin routes.
5. Install the two service unit files into /etc/systemd/system.
   Confirm service paths/users/env, limits and ownership before enabling.
   Use systemd-analyze verify and Caddy validate (without leaking the
   adapted config; it includes the enrollment secret). Set LimitCORE=0
   for every service and confirm journald/proxy settings do not log data.

       sudo systemctl daemon-reload
       sudo systemctl enable --now rusaai-plane rusaai-worker
       sudo systemctl status rusaai-plane rusaai-worker
       curl --fail http://127.0.0.1:8787/health

   Only after actual worker health and TLS verification enable the
   reviewed Caddy service. From unauthorized client, POST /api/flow/pair
   must be 403 even with an injected enrollment header. From exact
   owner VPN peer, set HTTPS endpoint in RusaAi and tap Sambungkan once.
   Require the app's authenticated ONLINE status; approve a synthetic
   prompt, then verify reply. Reboot VM, verify persisted binding and
   fresh heartbeat; perform negative checks with an unauthorized client.
   Do **not** mark production before this live QC.
6. Stop services using systemctl when necessary. Stopping them does not
   stop VM billing. To revoke server binding, owner stops controller,
   archives/deletes the state file **after explicit approval** (contains
   projects), rotates enrollment and worker secrets, and repeats private
   enrollment. Never clear state by untrusted remote request.

## Local QC

    python3 mode-flow-control-plane/vps/test_vps.py
    .venv/bin/python mode-flow-control-plane/vps/smoke_real.py \
       /absolute/path/to/model.gguf <publisher-sha256>

Fixture tests HTTP contract, authentication, heartbeat, re-pair, private
state, fail-closed policies, worker busy and failure; no network beyond
loopback. Real smoke loads Qwen, sends only synthetic requests, checks
offline transition and restarts the worker. Real serving needs Linux
memory guard, actual native wheel/source build, and the official GGUF.
No VM provisioning, actual Google login, paid resource, VPN, DNS or
public TLS performed by these tests.

Additional tested proxy gate: run `CADDY_BIN=/path/to/caddy python3
mode-flow-control-plane/vps/test_proxy.py`. See [actual QC](QC-2026-12-29.md).

# Mode Flow 3.48 VPS candidate QC (29 Dec 2026)
APK source b7bdd9e11ee98e1f843041a8e0b8a947252968b0.
[CI #26](https://github.com/StrategyG/RusaAi/actions/runs/52563230135)
all four jobs green: VPS Flow Android 8/8; legacy Flow Android 8/8;
native UI matrix 6/6, existing features 7/7; JVM 1687; HTTP 56/56,
UI source 52/52; control plane contracts 23/23 each (original and
hardened); VPS controller fixture succeeds; lint 0 errors, 328 warnings.
The previous CI #24 UI job failed because it still expected versionCode
61. Corrected gate plus UI screenshot status mismatch and obsolete
pairing controls; final #26 passed. Source-only CI artifact 18160979102,
ZIP SHA256 8aaac3144afcd9edb6bea86899386f77b09d41697f482280a6e53b15f920c831.

Repack ARM64 pilot with previously verified official .task model:
APK SHA256 e97b63927fde0b7d4f4d50832142d0497e8fc0c2b0a5699bd5071bc99ddf8f48;
576425856 bytes; ZIP SHA256
c6ca4c6b1d56aea29887710822b2105ab602968e437d061f4dee89d8ef13136f.
Apksigner v2/v3 and zipalign 16KB verified. New pilot signature only
(not production / incompatible with release upgrade).
Server candidate [VPS worker](https://github.com/StrategyG/RusaAi/tree/dot/flow-vps-autonomous-3.48/mode-flow-control-plane/vps);
actual Qwen CPU localhost 6/6 (2+3 => 5, 0.50 s; restart and
new output); Caddy proxy synthetic 6 assertions; no real Google VM
provisioned. Deployment explicitly not authorized. User subsequently
selected free interactive Colab; no VM billing or persistent worker
deployment. Free notebook documented in [colab](../colab/README.md).
Physical ARM64 inference, RAG pin, release signing, live cloud
deployment and production remain unverified.

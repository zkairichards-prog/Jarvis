# Handoff

Continue from the `independence/jarvis-migration` branch in `/root/Jarvis`.

Build the sidecar and native helpers:

```sh
cd showcase/tauri/sidecar
npm ci
npm test

cd ..
./build.sh dev
```

Run the native shell:

```sh
cd showcase/tauri/src-tauri
cargo test
```

Before release, complete Windows cross-build or native build, create an NSIS/MSI
installer, verify clean install/upgrade/uninstall, and test Ollama with
`qwen3:4b` and `qwen3-vl:4b-instruct`.

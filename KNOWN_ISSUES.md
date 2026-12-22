# Known Issues

- Windows packaging and clean installation were not executable in this Linux environment.
- macOS and Windows-native computer/voice tests are skipped outside those platforms.
- The existing sidecar still contains optional third-party provider integrations.
- Some historical Roamies text remains only as migration or legal attribution context.
- Native Rust build requires the platform helper binaries produced by `build.sh`.
- `npm audit` reports a critical transitive `cross-spawn` advisory and lower-severity
  `css-what`, `node-forge`, and `semver` advisories; dependency upgrades require review.

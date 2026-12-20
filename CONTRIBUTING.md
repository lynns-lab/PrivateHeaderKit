# Contributing

PrivateHeaderKit uses Swift 6.3 as its baseline. Source builds require Xcode with
`xcrun`, the iOS Simulator SDK, the watchOS Simulator SDK, and the iPhoneOS SDK.

## Tests

Run the full Swift test suite:

```bash
swift test
```

Run the release-script contract tests when changing installation, packaging,
or release publication. The publication tests use an in-memory GitHub client:

```bash
scripts/test-release-scripts.sh
```

Regular tests must be deterministic. Use fixture trees, injected environments,
and stub command runners. Do not make the default suite depend on the host dyld
shared cache, installed applications, simulator availability or boot state,
wall-clock timing, generated `swiftc` binaries, network access, or stress
loops. Gate a necessary integration smoke test behind an explicit opt-in such
as `PHK_RUN_INTEGRATION_TESTS=1`.

## Optional Objective-C Bind Integration Test

Run file-backed dumps against an installed iOS 27.x Simulator runtime:

```bash
PHK_RUN_INTEGRATION_TESTS=1 \
PHK_OBJC_BIND_RUNTIME_ROOT="/path/to/iOS 27.1.simruntime/Contents/Resources/RuntimeRoot" \
swift test --filter ObjCChainedBindIntegrationTests
```

The test covers AdSupport, BrowserKit, SensorKit, and MetricKit without runtime
supplementation. It checks class roots and generated headers, including AdSupport's class methods,
and verifies that Objective-C metadata diagnostics are empty. A booted Simulator
is not required for this test.

## Optional Ghidra Integration Test

The default suite uses an injected command runner and does not require Ghidra.
To compile a small local ObjC++ fixture and exercise real C/C++/Objective-C
decompilation, missing/data/ambiguous symbol errors, and the temporary workspace:

```bash
PHK_RUN_INTEGRATION_TESTS=1 \
GHIDRA_HOME=/path/to/ghidra \
JAVA_HOME=/path/to/jdk/Contents/Home \
swift test --filter PrivateHeaderKitGhidraIntegrationTests
```

This opt-in test requires Xcode and a Ghidra installation with a working native
decompiler. It uses no external model service.

## iOS Compile Check

Compile the platform-neutral Core target and its test surface for iOS without
launching a simulator:

```bash
PHK_IOS_SIMULATOR_SDK="$(xcrun --sdk iphonesimulator --show-sdk-path)"
PHK_IOS_SIMULATOR_TRIPLE="$(uname -m)-apple-ios17.0-simulator"
PHK_IOS_BUILD_SCRATCH="$PWD/.build/privateheaderkit-ios-compile/$PHK_IOS_SIMULATOR_TRIPLE"
swift build \
  --scratch-path "$PHK_IOS_BUILD_SCRATCH" \
  --sdk "$PHK_IOS_SIMULATOR_SDK" \
  --triple "$PHK_IOS_SIMULATOR_TRIPLE" \
  --target PrivateHeaderKitCore
swift build \
  --scratch-path "$PHK_IOS_BUILD_SCRATCH" \
  --sdk "$PHK_IOS_SIMULATOR_SDK" \
  --triple "$PHK_IOS_SIMULATOR_TRIPLE" \
  --target PrivateHeaderKitCoreTests
```

## watchOS Compile Check

Compile the Core surface, its test surface, and the shared simulator-helper
product for watchOS without launching a simulator:

```bash
PHK_WATCHOS_SIMULATOR_SDK="$(xcrun --sdk watchsimulator --show-sdk-path)"
PHK_WATCHOS_SIMULATOR_TRIPLE="arm64-apple-watchos-simulator"
PHK_WATCHOS_BUILD_SCRATCH="$PWD/.build/privateheaderkit-watchos-compile/$PHK_WATCHOS_SIMULATOR_TRIPLE"
swift build \
  --scratch-path "$PHK_WATCHOS_BUILD_SCRATCH" \
  --sdk "$PHK_WATCHOS_SIMULATOR_SDK" \
  --triple "$PHK_WATCHOS_SIMULATOR_TRIPLE" \
  --target PrivateHeaderKitCore
swift build \
  --scratch-path "$PHK_WATCHOS_BUILD_SCRATCH" \
  --sdk "$PHK_WATCHOS_SIMULATOR_SDK" \
  --triple "$PHK_WATCHOS_SIMULATOR_TRIPLE" \
  --target PrivateHeaderKitCoreTests
swift build \
  --scratch-path "$PHK_WATCHOS_BUILD_SCRATCH" \
  --sdk "$PHK_WATCHOS_SIMULATOR_SDK" \
  --triple "$PHK_WATCHOS_SIMULATOR_TRIPLE" \
  --product privateheaderkit-sim-helper
```

The SwiftPM product keeps the name `privateheaderkit-sim-helper` for both
Simulator platforms. Release staging installs the watchOS build as
`privateheaderkit-watch-sim-helper` so each Mach-O platform remains explicit.

## iPhoneOS Compile Check

Compile the iPhoneOS helper and Core test surface without connecting to a device:

```bash
scripts/build-release.sh --version dev --platform iphoneos --test
```

This uses `arm64-apple-ios17.0` and the selected Xcode's iPhoneOS SDK. Staging
produces `privateheaderkit-device-helper` and its
`privateheaderkit-runtime-iphoneos` directory. The peer's bootstrap and code
signing policy must permit the helper to run. The build uses ad hoc signing;
it does not install a bootstrap or provision a physical device.

SSH generation tests use fixture filesystem metadata, an injected command
runner, and binary archive chunks. They do not need an SSH server or a connected
device. Test the public CLI against a configured SSH peer separately when
changing deployment or device execution.

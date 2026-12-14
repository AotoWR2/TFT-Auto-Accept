# SignPath setup for maintainers

These are proposed configurations for two separate GitHub Actions artifact ZIPs. They grant no signing access. TFT Queue 1.1 ships unsigned.

1. Confirm MFA on GitHub and SignPath, review the [Foundation conditions](https://signpath.org/terms), document dependency licenses and provide the project, release, scan and policy links with the [application](https://signpath.org/apply). Disclose the unresolved historical v1.0 report.
2. Once accepted, authorize the trusted GitHub integration only for this repository. Require manual approval and restrict requests to reviewed release tags. Set the project metadata restrictions in SignPath using the two XML templates. Update both version constraints for each version.
3. In the [trusted GitHub workflow](https://docs.signpath.io/trusted-build-systems/github), upload only TFTQueue.exe at the archive root, submit the artifact ID, verify the approved signature and return it to the staging directory before running payload.py. Never sign third-party DLLs.
4. Package the signed app, then submit only the stable installer at the archive root using the installer configuration. Verify the timestamp and expected publisher on both binaries. Generate checksums and provenance from the final bytes. Run all release scans before publishing.
5. On approval, add the required attribution to the public policy for releases actually signed by the Foundation, using the wording and links in the [current conditions](https://signpath.org/terms). Keep historical unsigned downloads clearly identified.

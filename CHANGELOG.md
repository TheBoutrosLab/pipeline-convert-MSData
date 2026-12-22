# Changelog

All notable changes to `pipeline-convert-MSData` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Update release action to use GitHub App

## [1.2.1] - 2026-12-02

### Fixed

- Format regenerated mzML indexes as indented XML and write the closing
  tag on its own final line for MSFragger.

## [1.2.0] - 2026-12-02

### Fixed

- Normalize mzML spectrum IDs for MSBooster using the declared native ID
  format, preserving scan numbers, peak data, and the final output filename.
  Existing mzML files can be normalized without conversion.

## [1.1.4] - 2026-11-20

### Changed

- Migrate the pipeline license from GPL to BSD 3-Clause and update license documentation; shared code and third-party tools retain their respective licenses.

## [1.1.3] - 2026-11-17

### Changed

- Moved the ProteoWizard stack limit and writable Wine prefix setup into the
  Apptainer profile for use across clusters, replacing the Pines profile.
- Updated Pines integration tests to select only the `apptainer` profile.
- Clarified release tarball downloads, configuration setup, and local run commands.

## [1.1.2] - 2026-11-17

### Added

- Added a Pines execution profile with an 8 MiB stack limit to allow Wine to
  start ([#13](https://github.com/TheBoutrosLab/pipeline-convert-MSData/issues/13))
  and a separate writable Wine prefix for each ProteoWizard task to enable
  RAW conversion ([#14](https://github.com/TheBoutrosLab/pipeline-convert-MSData/issues/14)).

### Changed

- Replaced the Bash NFTest launcher with a Python launcher that runs NFTest
  using the active Python environment.
- Added configurable test storage through `NFT_RUN_ROOT`, including relative
  paths, and optional cluster selection through `NFT_CLUSTER`. Blarc runs add
  the Slurm job ID directory, while Pines runs select the `apptainer,pines`
  profiles automatically. Runs without a cluster selection use the configured
  root directly.
- Renamed the integration-test data variable to `TEST_DATA_DIR` and updated
  inputs to use the `ecoli_lfq` and `ecoli_swath` dataset directories.

## [1.1.1] - 2026-11-07

### Fixed

- Preserve input basenames when they are unique within every sample. If any
  sample has an overlapping basename, append fraction IDs to all outputs in the
  experiment and retain the chosen names through indexing and peak picking.

## [1.1.0] - 2026-11-06

### Added

- Support multiple samples and fractions in one CSV, with sample-specific output
  directories and fraction-prefixed filenames.

## [1.0.0] - 2026-10-09

### Added

- Reimplemented raw mass-spectrometry data conversion as an independently
  released Nextflow pipeline.
- Added conversion with ProteoWizard and OpenMS, including vendor-specific and
  OpenMS `PeakPickerHiRes` peak picking.
- Added optional mzML rewriting and indexing with OpenMS `FileConverter`.
- Added CSV input support for mass-spectrometry data and WIFF scan companion
  files, including early validation of required WIFF companions.
- Added configurable intermediate-file retention and pipeline run reports.
- Added Docker, Apptainer, and Singularity execution profiles.
- Added infrastructure-neutral resource allocation through the shared resource
  handler, including per-process resource multipliers.
- Added configuration templates for ProteoWizard and OpenMS workflows.
- Added NFTest integration cases for conversion, scan companions, indexing,
  and OpenMS peak picking.
- Added environment-variable expansion for integration-test CSV files and a
  Slurm scratch-directory test runner.
- Added pipeline metadata, parameter schema, documentation, and workflow diagram.

[1.0.0]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/releases/tag/v1.0.0
[1.1.0]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.0.0...v1.1.0
[1.1.1]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.1.0...v1.1.1
[1.1.2]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.1.1...v1.1.2
[1.1.3]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.1.2...v1.1.3
[1.1.4]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.1.3...v1.1.4
[1.2.0]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.1.4...v1.2.0
[1.2.1]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.2.0...v1.2.1
[unreleased]: https://github.com/TheBoutrosLab/pipeline-convert-MSData/compare/v1.2.1...HEAD

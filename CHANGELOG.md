# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - Unreleased

### Changed

- Require Python 3.11 or newer (previously 3.10). Remove Python 3.10 from CI,
  release validation and package classifiers; target Python 3.11 in Ruff and Mypy.
- Add stable Python 3.15 to CI, release validation and package classifiers.
  Test Python 3.16 pre-releases in CI as a non-blocking compatibility check.

### Added

- All four SMS Flow operations and typed response models in both clients.
- GET simple send with encoded URL segments and line-break rejection.
- Group SMS cancellation references.
- NotAcceptableError (406) and InternalServerError (500).
- Opt-in timezone-aware contact and log timestamps, retaining legacy defaults.
- Regression tests for documented API responses and outgoing request contracts.

### Fixed

- Upgrade CI and release actions to Node.js 24-compatible versions.
- Configure the async fixture loop scope explicitly and retain coverage reports
  in GitHub Actions; authenticate Codecov uploads using OIDC in a separate job.
- Preserve HTTP 207 partial send results instead of raising a request-level error.
- Parse list, object, string and non-JSON API errors.
- Preserve explicit Unix timestamp zero in requests.
- Correct README badges, merge conflict markers and development commands.
- Document the log polling limit and safe retry behavior.
- Centralize package version metadata, fix coverage/import configuration and
  gate tag-based publishing on validation.

## [1.0.0] - 2025-12-04

### Added

- Initial release
- Synchronous client (`CPSMSClient`)
- Asynchronous client (`AsyncCPSMSClient`)
- Full SMS API support:
  - `send_sms()` - Send to one or multiple recipients
  - `send_to_group()` - Send to contact group
  - `delete_sms()` - Cancel scheduled SMS
  - `get_credit()` - Check account balance
- Full Group API support:
  - `create_group()`
  - `list_groups()`
  - `update_group()`
  - `delete_group()`
- Full Contact API support:
  - `create_contact()`
  - `list_contacts()`
  - `update_contact()`
  - `delete_contact()`
  - `list_group_membership()`
- SMS Log API:
  - `get_log()` with date filtering
- Typed dataclasses for all response objects
- Custom exceptions for error handling
- Context manager support for both clients
- Support for scheduled SMS with datetime objects
- Support for Unicode messages (SMSFormat.UNICODE)
- Support for flash SMS
- Delivery report webhook URL support

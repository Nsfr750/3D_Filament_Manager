# Security Policy

## Supported Versions

Security updates are provided for the latest released version of
3D Filament Manager.

| Version | Supported          |
| ------- | ------------------ |
| 1.3.x   | :white_check_mark: |
| < 1.3   | :x:                |

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please report it
responsibly:

- **Email:** [info@tuxxle.org](mailto:info@tuxxle.org)
- **GitHub:** open a private security advisory on
  [github.com/Nsfr750](https://github.com/Nsfr750)

Please **do not** open a public issue for security vulnerabilities.

When reporting, please include:

- A description of the vulnerability
- Steps to reproduce the issue
- The affected version(s)
- Any potential impact

You should receive an acknowledgement within a few days. We will work with
you to understand and resolve the issue before any public disclosure.

## Scope

This application stores filament data as local XML files, settings as JSON
files in the user's home directory (`~/.3d_filament_manager/`), and creates
local ZIP backups. It does not transmit data to external servers. Reports
about unsafe file handling, code execution through crafted `.fdm_material`
files or ZIP archives (e.g. Zip Slip), and credential or data leakage are
especially welcome.

# SSH-Manager

**SSH-Manager** is a lightweight, user-friendly tool to manage SSH connections, run commands across multiple hosts, and maintain organized host inventories. Designed for system administrators, devops engineers, and students learning remote management, it provides both a simple CLI and a GUI-friendly workflow (compatible with GitHub Desktop / local UIs).

> **Security notice:** Use SSH-Manager only on systems and hosts you are authorized to access. Protect private keys and credentials; follow your organization’s security policies.

## Key features
- Maintain a hosts inventory (JSON / YAML) with hostnames, ports, users, and optional labels/tags.
- Connect to single or multiple hosts and run commands concurrently.
- Support for password, SSH key authentication, and agent forwarding.
- Save command output to per-host logs.
- Basic concurrency control and timeout options.
- Optional interactive menu for quick operations.
- Extensible codebase for adding features such as SFTP, file sync, and scheduled jobs.



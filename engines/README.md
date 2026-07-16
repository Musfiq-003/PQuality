# Engines

Pluggable analysis engines. Each subpackage implements the `IEngine` contract
from `plugins/base`. Engines are discovered via the plugin registry at runtime.

- `analysis/`   – static code analysis
- `quality/`    – code quality metrics
- `security/`   – SAST / dependency scanning
- `performance/` – performance profiling

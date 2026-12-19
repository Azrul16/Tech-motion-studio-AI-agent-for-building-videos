# Threat Model

## Attack Surface

### Network Exposure
- **Backend API**: 127.0.0.1:8000 (loopback only)
- **Ollama**: 127.0.0.1:11435 (loopback only)
- **Remotion Studio**: 127.0.0.1:random (dev only)
- **No external network listeners**

### Data Flow
```
User Input (script, audio) → Local Processing → Local Models → Local Render → Local Output
```

### Trust Boundaries
1. **User ↔ Backend**: Trusted local user
2. **Backend ↔ Ollama**: Local trusted service
3. **Backend ↔ Whisper**: Local trusted process
4. **Backend ↔ Renderer**: Local trusted process
5. **Research Providers**: Untrusted external (when enabled)

## Threats & Mitigations

| Threat | Likelihood | Impact | Mitigation |
|--------|------------|--------|------------|
| Path traversal in uploads | Medium | High | Strict path validation, sanitize filenames, no symlink following |
| SSRF via research URLs | Medium | High | Block private/link-local IPs, validate schemes, bounded body size |
| Malicious audio/script files | Low | Medium | Validate media types, size/duration quotas, safe parsers |
| Model prompt injection | Medium | Medium | Structured JSON output only, no code execution from model |
| Arbitrary command execution | Low | Critical | No shell=True, subprocess with explicit args only |
| Research data exfiltration | Low | High | No private data in queries, offline mode default |
| Output file overwrite | Low | Medium | Atomic writes, unique job directories |
| Resource exhaustion | Medium | Medium | Concurrency limits, quotas, timeouts |

## Security Controls

### Input Validation
- All file uploads: validate MIME type, extension, size
- Path sanitization: resolve within project root only
- No shell interpolation: `subprocess.run([cmd, arg1, arg2])`

### Network
- Bind all services to 127.0.0.1 only
- Check `Host` and `Origin` headers on mutating requests
- CSRF tokens for state-changing endpoints
- No wildcard CORS

### Research/External Requests
- Allowlist domains for direct doc fetching
- Block RFC1918, loopback, link-local addresses
- Timeout: 10s connect, 30s read
- Max body: 10 MB
- No redirect following to private IPs
- Cache results locally

### Model Safety
- Models output structured JSON only (Pydantic validated)
- No `eval`, `exec`, or dynamic code from model
- Bounded context and output tokens
- Temperature 0.2-0.4 for determinism

### Data Protection
- User data never leaves machine (except optional research)
- No telemetry, no external logging
- Deletion: explicit user action only
- Logs: no audio/script content in logs

## Residual Risks
- Ollama/Whisper vulnerabilities in model loading (mitigate: keep updated)
- Chromium/Remotion renderer exploits (mitigate: local-only, no untrusted content)
- Hardware resource exhaustion on 8GB system (mitigate: sequential stages, monitoring)

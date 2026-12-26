# ARCHITECTURE

> Status: v0.1.0 (M8). Gateway runs in a hardened container (D7).

## Diagram

```mermaid
flowchart LR
  subgraph Clients
    K[Kilo / Cline / Zoo / Aider / Open WebUI]
  end
  subgraph Gateway["Model Gateway + mode profile (container)"]
    A[aliases: fast coder heavy embed vision smart]
  end
  subgraph Servers["Tool servers (sandboxed, MCP stdio)"]
    W[workspace] SH[shell] N[notebook] KN[knowledge] B[browser] R[reports]
  end
  E[(Evidence Store: runs/<run_id>/)]
  K -->|C2 MCP tools| Servers
  K -->|C1 OpenAI /v1| Gateway
  Gateway --> Backends[Ollama / llama.cpp / cloud hybrid only]
  Servers -->|C4 writes| E
```

## Data flow
1. Client asks an alias via C1; gateway routes per active profile/mode.
2. Client calls tools via C2; servers validate paths, cap output, record steps.
3. Every step/claim/screenshot is written to the evidence store (C4).
4. `reports` builds a report only from the manifest; claims need evidence.

## Why each decision
See `DECISIONS.md`. Key: contracts fixed/modules free; agents are clients;
plain files; verify don't trust; safe by default; context is budget; no
telemetry/secrets.
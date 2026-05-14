# GemmaDiff 🔍

**Local AI Code Review powered by Gemma 4**

Review your git diffs with AI — completely offline, completely private.

![GemmaDiff Demo](demo.gif)

## Why GemmaDiff?

| Feature | Cloud Tools (GitHub Copilot, CodeRabbit) | GemmaDiff |
|---------|----------------------------------------|-----------|
| Privacy | ❌ Code sent to cloud | ✅ 100% local |
| Cost | $10-20/month | Free |
| Speed | Depends on network | ~5s on MacBook |
| Offline | ❌ | ✅ |
| Customizable | Limited | Full control |

## Quick Start

### Prerequisites

1. **Install Ollama** (if not already):
   ```bash
   brew install ollama  # macOS
   # or
   curl -fsSL https://ollama.com/install.sh | sh  # Linux
   ```

2. **Pull Gemma 4 model**:
   ```bash
   ollama pull gemma4:26b  # Recommended (best quality)
   # or
   ollama pull gemma4:4b   # Faster, lighter
   ```

3. **Install Python package**:
   ```bash
   pip install ollama
   ```

### Usage

```bash
# Review staged changes (most common)
python gemmadiff.py

# Review all unstaged changes
python gemmadiff.py --all

# Review a specific commit
python gemmadiff.py --commit abc123

# Review changes vs main branch (for PRs)
python gemmadiff.py --pr

# Use smaller model for faster review
python gemmadiff.py --model gemma4:4b

# Output as JSON (for CI/CD integration)
python gemmadiff.py --json
```

## Example Output

```
🔍 GemmaDiff - 本地 AI 代码审查

📝 审查暂存变更

📁 文件: src/auth.py, src/utils.py
📊 变更: +45 -12
🤖 正在分析代码...
⏱️  分析耗时: 4.2s

============================================================
📋 GemmaDiff Code Review
============================================================

📊 变更统计
   文件: 2 个
   新增: +45
   删除: -12

📝 总结
   Added JWT authentication with refresh token support
   风险等级: MEDIUM

⚠️  发现 2 个问题
------------------------------------------------------------

  🟠 #1 [HIGH] security
     📍 src/auth.py:23
     Hardcoded JWT secret key in source code
     💡 Move to environment variable: os.getenv('JWT_SECRET')

  🟡 #2 [MEDIUM] performance
     📍 src/auth.py:45
     Database query in loop (N+1 problem)
     💡 Use batch query: User.query.filter(User.id.in_(user_ids))

👍 做得好
   ✨ Good use of bcrypt for password hashing
   ✨ Proper token expiration handling

💡 改进建议
   • Add rate limiting for login endpoint
   • Add unit tests for token refresh logic

============================================================
Powered by Gemma 4 (local) • 2026-05-15 14:30:00
```

## Features

- 🔒 **100% Local** — Code never leaves your machine
- ⚡ **Fast** — ~5s review on MacBook Pro M3
- 🎯 **Structured Output** — JSON format for CI/CD integration
- 🔍 **Multi-category** — Security, bugs, performance, style
- 📊 **Diff Stats** — Lines changed, files affected
- 🎨 **Colorful Output** — Easy to scan in terminal

## Model Recommendations

| Model | Speed | Quality | Best For |
|-------|-------|---------|----------|
| `gemma4:26b` | ~5s | ★★★★★ | Production reviews |
| `gemma4:4b` | ~1s | ★★★☆☆ | Quick checks, CI/CD |

## CI/CD Integration

### GitHub Actions

```yaml
name: Code Review
on: [pull_request]

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ollama/ollama-action@v1
        with:
          model: gemma4:26b
      - run: |
          pip install ollama
          python gemmadiff.py --pr --json > review.json
      - uses: actions/github-script@v7
        with:
          script: |
            const review = require('./review.json')
            // Post review as PR comment
```

### Pre-commit Hook

```bash
#!/bin/bash
# .git/hooks/pre-commit
python gemmadiff.py --json | jq -r '.issues[] | "\(.severity): \(.description)"'
```

## How It Works

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   git diff  │────▶│   Gemma 4   │────▶│   Review    │
│             │     │   (local)   │     │   Report    │
└─────────────┘     └─────────────┘     └─────────────┘
      │                    │                    │
      │              256K context         Structured
      │              window               JSON output
      │
  Staged changes,
  commits, or PRs
```

## Privacy

Your code **never leaves your machine**. All processing happens locally using Ollama and Gemma 4. No API keys, no cloud services, no data collection.

## License

MIT

## Acknowledgments

- [Google Gemma 4](https://ai.google.dev/gemma) — The AI model powering the reviews
- [Ollama](https://ollama.com) — Local LLM runtime
- [DEV Community](https://dev.to) — For the Gemma 4 Challenge

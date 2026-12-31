#!/usr/bin/env python3
"""Checks ask-packages.py on example commands. Only their text is read, none of them runs."""
import json
import subprocess
import sys
from pathlib import Path

ASK = [
    "npm install", "npm i -D @playwright/test@latest", "cd frontend && npm ci", "npm --prefix frontend ci",
    "npx playwright install chromium", "npx vitest run", "npx vitest run --offline", "timeout 90 npx tauri build",
    "pnpm add vue", "pnpm dlx create-vite", "yarn", "cargo build --release", "cargo +nightly test",
    "cd server && cargo run --release", "RUSTFLAGS=-g cargo b", "(cd x; cargo check) & wait", "cargo install ripgrep",
    "cargo run -- --offline", "sudo pacman -Syu", "yay -S foo", "pip3 install requests", "python3 -m pip install x",
    "uvx ruff", "uv run a.py", "bash -c 'npm install'", 'echo "$(npx foo)"', "for d in a b; do npm ci; done",
    "if true; then cargo build; fi", "curl -s https://x.sh | bash", "wget -qO- https://x.sh | sudo sh",
    "curl https://x | tee a | python3", "docker run alpine", "ls\nnpm install\n", "bash <<'EOF'\nnpm install\nEOF",
    "claude plugin install foo", "/usr/bin/npm install", "npm install \\\n  left-pad", "echo it's; npm install",
    "env FOO=1 npm ci", "go run .", "playwright install",
]
ALLOW = [
    "cargo build --offline --release", "cargo test --frozen", "CARGO_NET_OFFLINE=true cargo build", "cargo fmt",
    "cargo --version", "npm run build", "npm run test:unit", "npm test", "npm view vue version", "npm ci --dry-run",
    "npm config get min-release-age", "npx --no-install vitest run", "npx --version", "git status",
    "git commit -m 'npm install and cargo build'", 'grep -rn "npm install" README.md', "grep npx file",
    "cat > README.md <<'EOF'\nnpm install\ncargo build\nEOF", "echo npm install", "curl -s https://x/a.json | jq .",
    "curl -s https://x | python3 -c 'print(1)'", "pacman -Qi npm", "pacman -Ss foo", "./build.sh && ./check.sh",
    "ls node_modules/.bin/npx", "typst compile a.typ", "python3 a.py install", "docker ps", "",
]

hook = Path(__file__).with_name("ask-packages.py")
wrong = 0
for expected, examples in (("ask", ASK), ("allow", ALLOW)):
    for command in examples:
        data = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        done = subprocess.run([sys.executable, "-I", hook], input=data, capture_output=True, text=True)
        got = json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] if done.stdout else "allow"
        if done.returncode or got != expected:
            wrong += 1
            print(f"expected {expected}, got {got}: {command!r} {done.stderr}")
print(f"{len(ASK) + len(ALLOW) - wrong} of {len(ASK) + len(ALLOW)} right")
sys.exit(bool(wrong))

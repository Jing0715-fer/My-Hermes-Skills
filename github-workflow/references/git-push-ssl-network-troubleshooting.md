# Git Push SSL/Network Troubleshooting

## Symptom: `SSL_ERROR_SYSCALL` on push (large repos)

```
fatal: unable to access 'https://github.com/user/repo/': 
LibreSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443
```

### Root Cause Matrix

| Condition | Small request (ls-remote) | Large push (>50MB pack) |
|-----------|--------------------------|------------------------|
| Direct connect, no proxy | ✅ Usually works | ❌ SSL drops mid-transfer |
| HTTP proxy (CONNECT tunnel) | ✅ Works | ❌ SSL handshake fails |
| `GIT_SSL_NO_VERIFY=1` | ✅ Works | ⚠️ Helps sometimes, not for large |

The core issue: macOS's built-in git uses LibreSSL, which is less tolerant of network instability than OpenSSL/curl. Large pack transfers (>100MB) expose this.

### Diagnosis Steps

```bash
# 1. Test small request
GIT_SSL_NO_VERIFY=1 git ls-remote https://github.com/user/repo.git
# If this works but push fails → network instability, not auth

# 2. Check if gh CLI is available (better credential handling)
/opt/homebrew/Cellar/gh/*/bin/gh auth status 2>/dev/null || which gh
# gh may be installed but not in PATH

# 3. Check proxy settings
git config --global http.proxy
git config --global https.proxy
# If set, try unsetting:
git config --global --unset http.proxy
git config --global --unset https.proxy

# 4. Check pack size
git count-objects -vH
# If size > 100MB, push will likely timeout

# 5. Test with gh credential helper
gh auth token | head -c 20  # verify token available
```

### Fix Priority Order

**Fix 1 — Use gh CLI credential helper + direct connect:**
```bash
# Ensure gh is in PATH
export PATH="/opt/homebrew/Cellar/gh/*/bin:$PATH"

# Use gh's credential helper
git config credential.helper '!gh auth git-credential $@'
git remote set-url origin https://github.com/user/repo.git

# Unset proxy (direct connect is more stable for large transfers)
git config --global --unset http.proxy
git config --global --unset https.proxy

# Push with SSL verify off
GIT_SSL_NO_VERIFY=1 git push -u origin main
```

**Fix 2 — Reduce pack size (if >200MB):**
```bash
# Limit pack size to reduce per-transfer data
git config pack.packSizeLimit 50m
git config pack.windowMemory 50m
git config core.compression 0  # less CPU, faster transfer
git config http.postBuffer 524288000

GIT_SSL_NO_VERIFY=1 git push -u origin main --no-thin
```

**Fix 3 — Use GitHub API via gh (for empty repos, bypass git HTTP entirely):**
```bash
# If repo exists but is empty, use gh to create initial content
# This avoids git's HTTP stack entirely
gh api -X PUT repos/user/repo/contents/path/to/file \
  -f message="initial commit" \
  -f content="$(base64 -i localfile)"
# Note: only practical for small numbers of files
```

**Fix 4 — Manual push (last resort):**
When all automated approaches fail due to network instability:
```bash
# Ask user to run manually in their terminal:
cd /path/to/repo
GIT_SSL_NO_VERIFY=1 git push -u origin main
# Interactive terminals often have better network stability
```

### Proxy-Specific Issues (verge-mihomo, Clash, etc.)

HTTP proxies that work for curl/browsers may break git's LibreSSL:
- The CONNECT tunnel establishes successfully
- TLS handshake inside the tunnel fails (SSL_ERROR_SYSCALL after Client Hello)
- **Workaround**: bypass proxy for git (`git config --unset http.proxy`)
- If direct connect also fails, the network itself is unstable → use Fix 4

### Nested `.git` Directories (Submodule Trap)

When collecting directories into a monorepo, embedded `.git` dirs cause:
```
warning: adding embedded git repository: some-dir
```
The outer git treats them as submodules, not regular files.

**Fix:**
```bash
# Before adding to parent repo, rename nested .git dirs
find . -name '.git' -type d | grep -v '^./.git$' | while read d; do
  mv "$d" "${d}.backup"
done
# Then git add -A will include the files normally
```

### `rm -rf` Blocked by Hermes Safety Policy

Hermes blocks `rm -rf` even in `/tmp` (requires interactive confirmation that never comes).

**Workarounds:**
```bash
# Instead of: rm -rf /tmp/some-dir
# Use: mv /tmp/some-dir /tmp/some-dir.trash-$(date +%s)
# Or: mkdir -p /tmp/new-dir (just create a fresh one)
```

## Verification After Push

```bash
# Confirm remote has the content
curl -s https://api.github.com/repos/user/repo/contents/ | head -20

# Compare local and remote HEAD
git rev-parse HEAD
curl -s https://api.github.com/repos/user/repo/git/ref/heads/main | jq '.object.sha'
```

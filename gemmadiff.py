#!/usr/bin/env python3
"""
GemmaDiff - Local AI Code Review powered by Gemma 4

Usage:
    gemmadiff                  # Review staged changes
    gemmadiff --all            # Review all unstaged changes
    gemmadiff --commit abc123  # Review a specific commit
    gemmadiff --pr             # Review changes vs main branch
"""

import argparse
import subprocess
import sys
import json
import time
from typing import Optional

try:
    import ollama
except ImportError:
    print("❌ 请先安装 ollama: pip install ollama")
    sys.exit(1)


# ──────────────────────────────────────────────
# Colors for terminal output
# ──────────────────────────────────────────────

class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RESET = '\033[0m'


# ──────────────────────────────────────────────
# Git operations
# ──────────────────────────────────────────────

def run_git(args: list[str]) -> tuple[int, str, str]:
    """Run a git command and return (returncode, stdout, stderr)."""
    try:
        result = subprocess.run(
            ['git'] + args,
            capture_output=True,
            text=True,
            timeout=30
        )
        return result.returncode, result.stdout, result.stderr
    except FileNotFoundError:
        print(f"{Colors.RED}❌ Git 未安装{Colors.RESET}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print(f"{Colors.RED}❌ Git 命令超时{Colors.RESET}")
        sys.exit(1)


def get_staged_diff() -> Optional[str]:
    """Get diff of staged changes."""
    code, stdout, stderr = run_git(['diff', '--cached'])
    if code != 0:
        print(f"{Colors.RED}❌ 获取 diff 失败: {stderr}{Colors.RESET}")
        return None
    return stdout if stdout.strip() else None


def get_all_diff() -> Optional[str]:
    """Get diff of all unstaged changes."""
    code, stdout, stderr = run_git(['diff'])
    if code != 0:
        print(f"{Colors.RED}❌ 获取 diff 失败: {stderr}{Colors.RESET}")
        return None
    return stdout if stdout.strip() else None


def get_commit_diff(commit: str) -> Optional[str]:
    """Get diff of a specific commit."""
    code, stdout, stderr = run_git(['show', '--stat', commit])
    if code != 0:
        print(f"{Colors.RED}❌ 无效的 commit: {commit}{Colors.RESET}")
        return None
    
    code2, diff, _ = run_git(['diff', f'{commit}~1', commit])
    return diff if diff.strip() else None


def get_pr_diff() -> Optional[str]:
    """Get diff vs main branch."""
    # Try to find the main branch
    for branch in ['main', 'master']:
        code, stdout, _ = run_git(['rev-parse', '--verify', branch])
        if code == 0:
            code2, diff, _ = run_git(['diff', f'{branch}...HEAD'])
            return diff if diff.strip() else None
    
    print(f"{Colors.YELLOW}⚠️  找不到 main/master 分支{Colors.RESET}")
    return None


def get_diff_stats(diff: str) -> dict:
    """Parse diff to get statistics."""
    lines = diff.split('\n')
    files_changed = set()
    additions = 0
    deletions = 0
    
    for line in lines:
        if line.startswith('diff --git'):
            # Extract filename
            parts = line.split(' b/')
            if len(parts) > 1:
                files_changed.add(parts[1])
        elif line.startswith('+') and not line.startswith('+++'):
            additions += 1
        elif line.startswith('-') and not line.startswith('---'):
            deletions += 1
    
    return {
        'files': len(files_changed),
        'file_list': sorted(files_changed),
        'additions': additions,
        'deletions': deletions,
        'total_lines': additions + deletions
    }


# ──────────────────────────────────────────────
# AI Review
# ──────────────────────────────────────────────

REVIEW_SYSTEM_PROMPT = """You are a senior code reviewer. Analyze the git diff and provide a structured review.

## Output Format

Respond in the following JSON format:
{
  "summary": "One-line summary of the changes",
  "risk_level": "low|medium|high|critical",
  "issues": [
    {
      "severity": "critical|high|medium|low|info",
      "category": "security|bug|performance|style|maintainability",
      "file": "filename.py",
      "line": 42,
      "description": "What the issue is",
      "suggestion": "How to fix it"
    }
  ],
  "positive": ["Good practices you noticed"],
  "suggestions": ["General improvement suggestions"]
}

## Review Checklist
- Security vulnerabilities (SQL injection, XSS, hardcoded secrets, etc.)
- Bugs and logic errors
- Performance issues
- Error handling gaps
- Code style and readability
- Missing tests
- Documentation gaps

## Rules
- Be specific and actionable
- Include line numbers when possible
- Focus on real issues, not nitpicks
- If the code looks good, say so
- Respond in the same language as the code comments"""


def review_diff(diff: str, model: str = 'gemma4:26b') -> Optional[dict]:
    """Send diff to Gemma 4 for review."""
    
    # Truncate if too long (keep under 100K chars for safety)
    if len(diff) > 100000:
        diff = diff[:100000] + "\n\n[... diff truncated ...]"
    
    print(f"{Colors.DIM}🤖 正在分析代码...{Colors.RESET}")
    start_time = time.time()
    
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {
                    'role': 'system',
                    'content': REVIEW_SYSTEM_PROMPT
                },
                {
                    'role': 'user',
                    'content': f"Review this git diff:\n\n```diff\n{diff}\n```"
                }
            ],
            options={
                'temperature': 0.1,  # Low temperature for consistent output
                'num_predict': 4096
            }
        )
        
        elapsed = time.time() - start_time
        print(f"{Colors.DIM}⏱️  分析耗时: {elapsed:.1f}s{Colors.RESET}")
        
        # Parse JSON from response
        content = response['message']['content']
        
        # Try to extract JSON from the response
        # Sometimes the model wraps it in markdown code blocks
        if '```json' in content:
            json_str = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            json_str = content.split('```')[1].split('```')[0].strip()
        else:
            json_str = content.strip()
        
        return json.loads(json_str)
        
    except json.JSONDecodeError as e:
        print(f"{Colors.YELLOW}⚠️  AI 返回格式异常，尝试解析...{Colors.RESET}")
        # Return a basic structure with the raw response
        return {
            "summary": "Review completed (format parsing issue)",
            "risk_level": "unknown",
            "issues": [],
            "positive": [],
            "suggestions": [content[:500]]
        }
    except Exception as e:
        print(f"{Colors.RED}❌ AI 分析失败: {e}{Colors.RESET}")
        return None


# ──────────────────────────────────────────────
# Output formatting
# ──────────────────────────────────────────────

RISK_COLORS = {
    'low': Colors.GREEN,
    'medium': Colors.YELLOW,
    'high': Colors.RED,
    'critical': Colors.RED + Colors.BOLD,
    'unknown': Colors.DIM
}

SEVERITY_ICONS = {
    'critical': '🔴',
    'high': '🟠',
    'medium': '🟡',
    'low': '🔵',
    'info': '⚪'
}


def print_review(review: dict, stats: dict):
    """Pretty print the review results."""
    
    print(f"\n{'='*60}")
    print(f"{Colors.BOLD}{Colors.CYAN}📋 GemmaDiff Code Review{Colors.RESET}")
    print(f"{'='*60}\n")
    
    # Stats
    print(f"{Colors.BOLD}📊 变更统计{Colors.RESET}")
    print(f"   文件: {stats['files']} 个")
    print(f"   新增: {Colors.GREEN}+{stats['additions']}{Colors.RESET}")
    print(f"   删除: {Colors.RED}-{stats['deletions']}{Colors.RESET}")
    print()
    
    # Summary
    risk_color = RISK_COLORS.get(review.get('risk_level', 'unknown'), Colors.DIM)
    risk_level = review.get('risk_level', 'unknown').upper()
    
    print(f"{Colors.BOLD}📝 总结{Colors.RESET}")
    print(f"   {review.get('summary', 'N/A')}")
    print(f"   风险等级: {risk_color}{risk_level}{Colors.RESET}")
    print()
    
    # Issues
    issues = review.get('issues', [])
    if issues:
        print(f"{Colors.BOLD}⚠️  发现 {len(issues)} 个问题{Colors.RESET}")
        print(f"{'-'*60}")
        
        for i, issue in enumerate(issues, 1):
            severity = issue.get('severity', 'info')
            icon = SEVERITY_ICONS.get(severity, '⚪')
            category = issue.get('category', 'general')
            file_info = issue.get('file', '')
            line_info = f":{issue.get('line', '')}" if issue.get('line') else ''
            
            print(f"\n  {icon} #{i} [{severity.upper()}] {category}")
            if file_info:
                print(f"     📍 {file_info}{line_info}")
            print(f"     {issue.get('description', '')}")
            if issue.get('suggestion'):
                print(f"     💡 {Colors.CYAN}{issue['suggestion']}{Colors.RESET}")
    else:
        print(f"{Colors.GREEN}✅ 未发现明显问题{Colors.RESET}")
    
    # Positive
    positive = review.get('positive', [])
    if positive:
        print(f"\n{Colors.BOLD}{Colors.GREEN}👍 做得好{Colors.RESET}")
        for p in positive:
            print(f"   ✨ {p}")
    
    # Suggestions
    suggestions = review.get('suggestions', [])
    if suggestions:
        print(f"\n{Colors.BOLD}{Colors.BLUE}💡 改进建议{Colors.RESET}")
        for s in suggestions:
            print(f"   • {s}")
    
    print(f"\n{'='*60}")
    print(f"{Colors.DIM}Powered by Gemma 4 (local) • {time.strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}")
    print()


# ──────────────────────────────────────────────
# Main CLI
# ──────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description='GemmaDiff - Local AI Code Review powered by Gemma 4',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  gemmadiff                  Review staged changes
  gemmadiff --all            Review all changes
  gemmadiff --commit abc123  Review a commit
  gemmadiff --pr             Review vs main branch
  gemmadiff --model gemma4:4b  Use smaller model
        """
    )
    
    parser.add_argument('--all', '-a', action='store_true',
                        help='Review all unstaged changes')
    parser.add_argument('--commit', '-c', type=str,
                        help='Review a specific commit')
    parser.add_argument('--pr', '-p', action='store_true',
                        help='Review changes vs main branch')
    parser.add_argument('--model', '-m', type=str, default='gemma4:26b',
                        help='Ollama model to use (default: gemma4:26b)')
    parser.add_argument('--json', '-j', action='store_true',
                        help='Output as JSON')
    
    args = parser.parse_args()
    
    # Get the diff based on mode
    print(f"{Colors.CYAN}🔍 GemmaDiff - 本地 AI 代码审查{Colors.RESET}\n")
    
    if args.commit:
        print(f"📦 审查 commit: {args.commit}")
        diff = get_commit_diff(args.commit)
    elif args.pr:
        print(f"🔀 审查 PR (vs main)")
        diff = get_pr_diff()
    elif args.all:
        print(f"📝 审查所有未暂存变更")
        diff = get_all_diff()
    else:
        print(f"📝 审查暂存变更")
        diff = get_staged_diff()
    
    if not diff:
        print(f"{Colors.YELLOW}⚠️  没有找到代码变更{Colors.RESET}")
        print(f"\n提示:")
        print(f"  • 使用 `git add` 暂存文件后运行 `gemmadiff`")
        print(f"  • 使用 `gemmadiff --all` 审查所有变更")
        print(f"  • 使用 `gemmadiff --commit <hash>` 审查特定提交")
        sys.exit(0)
    
    # Get stats
    stats = get_diff_stats(diff)
    
    # Show what we're reviewing
    print(f"\n{Colors.DIM}📁 文件: {', '.join(stats['file_list'][:5])}")
    if stats['files'] > 5:
        print(f"   ... 还有 {stats['files'] - 5} 个文件")
    print(f"📊 变更: +{stats['additions']} -{stats['deletions']}{Colors.RESET}")
    
    # Check diff size
    if stats['total_lines'] > 5000:
        print(f"{Colors.YELLOW}⚠️  变更量较大 ({stats['total_lines']} 行)，可能需要较长时间{Colors.RESET}")
    
    # Run review
    review = review_diff(diff, args.model)
    
    if not review:
        print(f"{Colors.RED}❌ 审查失败{Colors.RESET}")
        sys.exit(1)
    
    # Output
    if args.json:
        print(json.dumps(review, indent=2, ensure_ascii=False))
    else:
        print_review(review, stats)


if __name__ == '__main__':
    main()

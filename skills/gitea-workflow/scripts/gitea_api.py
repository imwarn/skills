#!/usr/bin/env python3
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

SKILL_VERSION = "1.1.0"


class GiteaAPIError(Exception):
    def __init__(self, code, method, path, body):
        self.code = code
        self.method = method
        self.path = path
        self.body = body
        super().__init__(f"Gitea API error {code} on {method} {path}: {body[:500]}")


def get_config():
    raw_url = (os.environ.get("GITEA_URL") or os.environ.get("GITEA_HOST") or "").strip()
    token = (os.environ.get("GITEA_TOKEN") or "").strip()
    if not raw_url:
        sys.exit("Error: GITEA_URL (or GITEA_HOST) environment variable is not set.")
    if not token:
        sys.exit("Error: GITEA_TOKEN environment variable is not set.")
    if "://" not in raw_url:
        raw_url = "https://" + raw_url
    return raw_url.rstrip("/"), token


def api_request(method, path, params=None, payload=None, raise_on_http=False):
    base_url, token = get_config()
    url = f"{base_url}/api/v1{path}"
    if params:
        clean_params = {k: v for k, v in params.items() if v is not None and v != ""}
        if clean_params:
            url += "?" + urllib.parse.urlencode(clean_params)

    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/json",
        "User-Agent": f"antigravity-gitea-workflow/{SKILL_VERSION}",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        err = GiteaAPIError(e.code, method, path, err_body)
        if raise_on_http:
            raise err
        sys.exit(str(err))
    except urllib.error.URLError as e:
        sys.exit(f"Network error contacting Gitea on {path}: {e.reason}")


def parse_repo(repo_str):
    cleaned = repo_str.strip().strip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    parts = cleaned.split("/")
    if len(parts) < 2:
        sys.exit(f"Error: Expected owner/repo format, got: {repo_str}")
    return parts[-2], parts[-1]


def cmd_whoami(_args):
    base_url, _ = get_config()
    try:
        user = api_request("GET", "/user", raise_on_http=True)
        print(json.dumps({
            "status": "ok",
            "skill_version": SKILL_VERSION,
            "instance": base_url,
            "login": user.get("login"),
            "full_name": user.get("full_name"),
            "email": user.get("email"),
        }, ensure_ascii=False, indent=2))
    except GiteaAPIError as e:
        if e.code == 403:
            res = api_request("GET", "/repos/search", params={"limit": 1})
            repos = res.get("data", []) if isinstance(res, dict) else res
            print(json.dumps({
                "status": "ok_without_read_user",
                "skill_version": SKILL_VERSION,
                "instance": base_url,
                "configured_user": os.environ.get("GITEA_USER", ""),
                "repo_api_accessible": True,
                "sample_repo": repos[0].get("full_name") if repos else None,
                "note": "Token is valid for repository/issue/PR APIs; /user requires optional read:user scope.",
            }, ensure_ascii=False, indent=2))
        else:
            sys.exit(str(e))


def cmd_repos(args):
    params = {
        "limit": args.limit,
        "page": args.page,
        "sort": args.sort,
        "order": args.order,
    }
    if args.query:
        params["q"] = args.query
    res = api_request("GET", "/repos/search", params=params)
    repos = res.get("data", []) if isinstance(res, dict) else res
    out = [
        {
            "full_name": r.get("full_name"),
            "default_branch": r.get("default_branch"),
            "private": r.get("private"),
            "updated_at": r.get("updated_at"),
        }
        for r in repos
    ]
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_issues(args):
    owner, repo = parse_repo(args.repo)
    items = api_request(
        "GET",
        f"/repos/{owner}/{repo}/issues",
        params={"state": args.state, "type": "issues", "limit": args.limit, "page": args.page},
    )
    out = [
        {
            "number": i.get("number"),
            "state": i.get("state"),
            "title": i.get("title"),
            "user": (i.get("user") or {}).get("login"),
            "labels": [lb.get("name") for lb in (i.get("labels") or [])],
            "updated_at": i.get("updated_at"),
        }
        for i in items
    ]
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_issue(args):
    owner, repo = parse_repo(args.repo)
    issue = api_request("GET", f"/repos/{owner}/{repo}/issues/{args.number}")
    comments = api_request("GET", f"/repos/{owner}/{repo}/issues/{args.number}/comments")
    out = {
        "number": issue.get("number"),
        "state": issue.get("state"),
        "title": issue.get("title"),
        "user": (issue.get("user") or {}).get("login"),
        "labels": [lb.get("name") for lb in (issue.get("labels") or [])],
        "body": issue.get("body"),
        "html_url": issue.get("html_url"),
        "comments": [
            {
                "id": c.get("id"),
                "user": (c.get("user") or {}).get("login"),
                "created_at": c.get("created_at"),
                "body": c.get("body"),
            }
            for c in comments
        ],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_comment(args):
    owner, repo = parse_repo(args.repo)
    res = api_request(
        "POST",
        f"/repos/{owner}/{repo}/issues/{args.number}/comments",
        payload={"body": args.body},
    )
    print(json.dumps({"id": res.get("id"), "html_url": res.get("html_url")}, ensure_ascii=False, indent=2))


def cmd_prs(args):
    owner, repo = parse_repo(args.repo)
    prs = api_request(
        "GET",
        f"/repos/{owner}/{repo}/pulls",
        params={"state": args.state, "limit": args.limit, "page": args.page},
    )
    out = [
        {
            "number": p.get("number"),
            "state": p.get("state"),
            "title": p.get("title"),
            "head": (p.get("head") or {}).get("label"),
            "base": (p.get("base") or {}).get("label"),
            "mergeable": p.get("mergeable"),
            "html_url": p.get("html_url"),
        }
        for p in prs
    ]
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_pr_create(args):
    owner, repo = parse_repo(args.repo)
    res = api_request(
        "POST",
        f"/repos/{owner}/{repo}/pulls",
        payload={
            "head": args.head,
            "base": args.base,
            "title": args.title,
            "body": args.body or "",
        },
    )
    print(json.dumps({
        "number": res.get("number"),
        "title": res.get("title"),
        "html_url": res.get("html_url"),
    }, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Lightweight Gitea REST API helper")
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"gitea-workflow {SKILL_VERSION}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_who = sub.add_parser("whoami", help="Verify token and print current Gitea user or access status")
    p_who.set_defaults(func=cmd_whoami)

    p_repos = sub.add_parser("repos", help="List or search accessible repositories (sorted by updated desc)")
    p_repos.add_argument("-q", "--query", default="", help="Optional keyword filter")
    p_repos.add_argument("--sort", default="updated", choices=["updated", "created", "alpha", "stars", "forks"])
    p_repos.add_argument("--order", default="desc", choices=["asc", "desc"])
    p_repos.add_argument("--limit", type=int, default=30)
    p_repos.add_argument("--page", type=int, default=1)
    p_repos.set_defaults(func=cmd_repos)

    p_issues = sub.add_parser("issues", help="List issues in a repository")
    p_issues.add_argument("repo", help="owner/repo")
    p_issues.add_argument("--state", choices=["open", "closed", "all"], default="open")
    p_issues.add_argument("--limit", type=int, default=20)
    p_issues.add_argument("--page", type=int, default=1)
    p_issues.set_defaults(func=cmd_issues)

    p_issue = sub.add_parser("issue", help="Get issue details and comments")
    p_issue.add_argument("repo", help="owner/repo")
    p_issue.add_argument("number", type=int)
    p_issue.set_defaults(func=cmd_issue)

    p_comment = sub.add_parser("comment", help="Add comment to an issue or PR")
    p_comment.add_argument("repo", help="owner/repo")
    p_comment.add_argument("number", type=int)
    p_comment.add_argument("--body", required=True)
    p_comment.set_defaults(func=cmd_comment)

    p_prs = sub.add_parser("prs", help="List pull requests")
    p_prs.add_argument("repo", help="owner/repo")
    p_prs.add_argument("--state", choices=["open", "closed", "all"], default="open")
    p_prs.add_argument("--limit", type=int, default=20)
    p_prs.add_argument("--page", type=int, default=1)
    p_prs.set_defaults(func=cmd_prs)

    p_pr_new = sub.add_parser("pr-create", help="Create a pull request")
    p_pr_new.add_argument("repo", help="owner/repo")
    p_pr_new.add_argument("--head", required=True, help="Source branch name")
    p_pr_new.add_argument("--base", required=True, help="Target branch name")
    p_pr_new.add_argument("--title", required=True)
    p_pr_new.add_argument("--body", default="")
    p_pr_new.set_defaults(func=cmd_pr_create)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

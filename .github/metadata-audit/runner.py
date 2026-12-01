import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

OWNER = "auraofintelligence"
ALLOWED = {"Coimas-Opportunity-Engine":1469800216,"redlands-mayoral-campaign":1449457480,"Sandy-Sports-Club":1467793128,"PLFC-members-club":1467175418,"carnival-of-opportunities":1455144179,"p4a-xyz-committees-inquiries":1447938323,"straddie-noticeboard-cloudflare":1466526323,"missing-middle-command-centre":1474004885,"joyful-responsible-abundance":1447007322,"aura-civic-establishment":1449385311,"p4a-membership":1449374472,"australian-legal-engine":1348026637,"australian-law-2012-lukes-relevance":1347923463,"ready-set-co-op-cultural-intelligence-node":1354371350,"ready-set-co-op-trust-hub":1245323972,"auraofintelligence.github.io":1298108646,"moreton-bay-community-wealth-and-mutuals":1263643573,"strange-but-true":1222474282,"outreach-cms":1440881002,"project-atlas":1353007991,"p4a-xyz-cinema":1291742856,"sandworm-subterranean-systems":1268828931}
HERE = Path(__file__).resolve().parent


class Stop(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Stop("Unexpected API redirect; repository identity needs review")


class GitHub:
    def __init__(self, token):
        self.token = token
        self.opener = build_opener(NoRedirect())

    def request(self, method, endpoint, body=None, etag=None):
        if not re.fullmatch(r"/repos/auraofintelligence/[A-Za-z0-9_.-]+(?:/topics)?", endpoint):
            raise Stop("Unexpected API endpoint")
        if method not in ("GET", "PATCH", "PUT"):
            raise Stop("Only About/topic API methods are permitted")
        if method == "PATCH" and (endpoint.endswith("/topics") or not body or not set(body) <= {"description", "homepage"}):
            raise Stop("Only About description/homepage fields may be patched")
        if method == "PUT" and (not endpoint.endswith("/topics") or set(body or {}) != {"names"}):
            raise Stop("Only additive topic replacements are permitted")
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "reviewed-repository-about-updates"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if etag:
            headers["If-Match"] = etag
        payload = None if body is None else json.dumps(body).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        try:
            with self.opener.open(Request("https://api.github.com" + endpoint, data=payload, headers=headers, method=method), timeout=30) as response:
                return json.load(response), response.headers.get("ETag")
        except HTTPError as error:
            raise Stop(f"GitHub returned HTTP {error.code} for {method} {endpoint}; no automatic retry") from None


def validate_plan(plan):
    if plan.get("schemaVersion") != 1 or plan.get("owner") != OWNER or type(plan.get("apply")) is not bool:
        raise Stop("Unexpected plan schema, owner or apply flag")
    rows = plan.get("repositories", [])
    if len(rows) != len(ALLOWED) or {r.get("name") for r in rows} != set(ALLOWED):
        raise Stop("The plan must contain exactly the reviewed 22 repositories")
    for row in rows:
        if row.get("repositoryId") != ALLOWED[row["name"]]:
            raise Stop("Repository identity differs from the reviewed allowlist")
        if set(row) != {"name", "repositoryId", "expectedDescriptionHash", "expectedHomepageHash", "description", "homepage", "addTopics", "existingTopics"}:
            raise Stop("Unexpected plan fields")
        if any(not isinstance(row[k], str) for k in ("description", "homepage")):
            raise Stop("About fields must be text")
        if len(row["description"]) > 350:
            raise Stop("Description exceeds GitHub's limit")
        if any(not isinstance(row[k], str) or not re.fullmatch(r"[a-f0-9]{64}", row[k]) for k in ("expectedDescriptionHash", "expectedHomepageHash")):
            raise Stop("Invalid snapshot hash")
        url = urlparse(row["homepage"])
        if url.scheme != "https" or not url.netloc or url.username or url.password:
            raise Stop("Expected a public HTTPS website")
        if type(row["addTopics"]) is not list or any(not isinstance(t, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,49}", t) for t in row["addTopics"]):
            raise Stop("Invalid additive topics")
    return rows


def guard_repository(row, current):
    if current.get("id") != row["repositoryId"] or current.get("full_name") != OWNER + "/" + row["name"]:
        raise Stop("Repository identity changed: " + row["name"])
    if current.get("private") or current.get("archived") or current.get("disabled") or current.get("visibility") != "public":
        raise Stop("Repository is no longer eligible: " + row["name"])
    for field, proposed, expected in (("description", "description", "expectedDescriptionHash"), ("homepage", "homepage", "expectedHomepageHash")):
        value = current.get(field) or ""
        if value != row[proposed] and hashlib.sha256(value.encode()).hexdigest() != row[expected]:
            raise Stop("Another editor changed " + row["name"] + " " + field + "; review before applying")


def merge_topics(existing, additions):
    merged = list(dict.fromkeys(existing))
    if len(merged) > 20:
        raise Stop("Current topics exceed the supported limit")
    deferred = []
    for topic in additions:
        if topic in merged:
            continue
        if len(merged) < 20:
            merged.append(topic)
        else:
            deferred.append(topic)
    return merged, deferred


def process(plan, api, apply=False):
    rows = validate_plan(plan)
    prepared = []
    for row in rows:
        endpoint = "/repos/" + OWNER + "/" + quote(row["name"], safe="")
        current, _ = api.request("GET", endpoint)
        guard_repository(row, current)
        merged, deferred = merge_topics(current.get("topics", []), row["addTopics"])
        patch = {field: row[field] for field in ("description", "homepage") if (current.get(field) or "") != row[field]}
        prepared.append((row, endpoint, current, merged, deferred, patch))
    reports = []
    for row, endpoint, before, merged, deferred, patch in prepared:
        original_topics = set(before.get("topics", []))
        if apply:
            current, _ = api.request("GET", endpoint)
            guard_repository(row, current)
            topics, etag = api.request("GET", endpoint + "/topics")
            original_topics |= set(topics["names"])
            merged, deferred = merge_topics(topics["names"], row["addTopics"])
            patch = {field: row[field] for field in ("description", "homepage") if (current.get(field) or "") != row[field]}
            if patch:
                api.request("PATCH", endpoint, patch)
            if set(merged) != set(topics["names"]):
                api.request("PUT", endpoint + "/topics", {"names": merged}, etag)
            after, _ = api.request("GET", endpoint)
            guard_repository(row, after)
            if any((after.get(field) or "") != row[field] for field in ("description", "homepage")):
                raise Stop("About verification failed: " + row["name"])
            actual_topics = set(after.get("topics", []))
            if not original_topics <= actual_topics or not set(merged) <= actual_topics:
                raise Stop("Topic preservation/verification failed: " + row["name"])
        reports.append({"repository": row["name"], "mode": "applied and verified" if apply else "preview only", "fields": sorted(patch), "addTopics": [t for t in merged if t not in original_topics], "deferredTopics": deferred})
    return reports


def summary(reports, apply):
    lines = ["# Reviewed repository About updates", "", "Applied and verified." if apply else "Preview only. No About fields or topics changed.", "", "| Repository | Fields | Added topics | Deferred topics |", "| --- | --- | --- | --- |"]
    for row in reports:
        lines.append("| " + " | ".join((row["repository"], ", ".join(row["fields"]) or "already current", ", ".join(row["addTopics"]) or "none", ", ".join(row["deferredTopics"]) or "none")) + " |")
    text = "\n".join(lines) + "\n"
    print(text)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as output:
            output.write(text)


def main():
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    apply = plan.get("apply") is True or os.environ.get("APPLY_REQUESTED", "false") == "true"
    if apply and (os.environ.get("GITHUB_REPOSITORY") != OWNER + "/project-atlas" or os.environ.get("GITHUB_REF") != "refs/heads/main"):
        raise Stop("Live writes run only from project-atlas main")
    token = os.environ.get("REPOSITORY_METADATA_TOKEN", "") if apply else os.environ.get("READ_TOKEN", "")
    if apply and not token:
        raise Stop("Save the short-lived REPOSITORY_METADATA_TOKEN Actions secret first")
    reports = process(plan, GitHub(token), apply)
    summary(reports, apply)


if __name__ == "__main__":
    try:
        main()
    except Stop as error:
        print("Stopped: " + str(error), file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print("Stopped due to " + type(error).__name__ + "; secret values and response bodies omitted", file=sys.stderr)
        sys.exit(1)

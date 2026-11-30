"""Fill in verified GitHub metadata before the first publication."""

import argparse
import json
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="Actual OWNER/REPOSITORY on GitHub")
    parser.add_argument("--maintainer", required=True, help="Actual GitHub username")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", args.repository):
        parser.error("Expected an actual OWNER/REPOSITORY, without URL or whitespace")
    username = args.maintainer.removeprefix("@")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", username):
        parser.error("Invalid GitHub username")
    root = Path(__file__).resolve().parents[1]
    manifest_path = root / "custom_components/patchmon/manifest.json"
    manifest = json.loads(manifest_path.read_text())
    repository_url = "https://github.com/" + args.repository
    manifest["documentation"] = repository_url + "#readme"
    manifest["issue_tracker"] = repository_url + "/issues"
    manifest["codeowners"] = ["@" + username]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print("Repository metadata prepared for " + repository_url)


if __name__ == "__main__":
    main()

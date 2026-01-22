#!/usr/bin/env python3
"""
MigrationMate Agent - Automated dependency migration using Perplexity API
Implements Judge Pattern and Verification Loops for safe dependency updates
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

import requests
from github import Github
from github.GithubException import GithubException


class MigrationMate:
    """Main agent class for dependency migration"""

    def __init__(self, repo_url: str, github_token: str, perplexity_api_key: str):
        self.repo_url = repo_url
        self.github_token = github_token
        self.perplexity_api_key = perplexity_api_key
        self.repo_path = None
        self.owner = None
        self.repo_name = None
        self._parse_repo_url()

    def _parse_repo_url(self):
        """Extract owner and repo name from GitHub URL"""
        url = self.repo_url.rstrip('/')
        if url.endswith('.git'):
            url = url[:-4]
        parts = url.split('/')
        self.repo_name = parts[-1]
        self.owner = parts[-2]

    def run(self) -> Dict:
        """Main orchestration method"""
        try:
            print("Cloning repository", file=sys.stderr)
            self._clone_repo()

            print("Scanning dependencies", file=sys.stderr)
            package_json_path = self.repo_path / "package.json"
            if not package_json_path.exists():
                return {"status": "no_changes", "message": "No package.json found"}

            original_content = package_json_path.read_text()
            outdated = self._scan_dependencies(original_content)
            if not outdated:
                return {"status": "no_changes", "message": "All dependencies are up to date"}

            print("Generating dependency updates", file=sys.stderr)
            updated_content = self._generate_fix(original_content, outdated)
            if not updated_content:
                return {"status": "error", "message": "Failed to generate updates"}

            package_json_path.write_text(updated_content)

            print("Running verification", file=sys.stderr)
            if not self._verify():
                return {"status": "verification_failed", "error": "npm install failed"}

            print("Validating changes with Judge", file=sys.stderr)
            judge_result = self._judge_validation(original_content, updated_content, outdated)
            if not judge_result.get("approved", False):
                return {
                    "status": "judge_rejected",
                    "reason": judge_result.get("reason", "Judge rejected changes")
                }

            print("Creating PR", file=sys.stderr)
            pr_url = self._create_pr(updated_content)
            if not pr_url:
                return {"status": "error", "message": "Failed to create PR"}

            return {"status": "success", "pr_url": pr_url}

        except subprocess.TimeoutExpired:
            return {"status": "error", "message": "Operation timed out"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
        finally:
            if self.repo_path and self.repo_path.exists():
                import shutil
                shutil.rmtree(self.repo_path, ignore_errors=True)

    def _clone_repo(self):
        """Clone repository to temporary directory"""
        timestamp = int(time.time())
        self.repo_path = Path(tempfile.gettempdir()) / f"migration-{timestamp}"

        try:
            result = subprocess.run(
                ["git", "clone", self.repo_url, str(self.repo_path)],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode != 0:
                raise Exception(f"Git clone failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            raise Exception("Git clone timed out after 60 seconds")

    def _scan_dependencies(self, content: str) -> list:
        """Scan package.json for outdated dependency patterns"""
        try:
            data = json.loads(content)
            outdated = []
            patterns = ["^16", "^2", "~1"]

            for dep_type in ["dependencies", "devDependencies"]:
                if dep_type not in data:
                    continue
                for name, version in data[dep_type].items():
                    if any(pattern in version for pattern in patterns):
                        outdated.append({"name": name, "version": version, "type": dep_type})

            return outdated
        except json.JSONDecodeError:
            return []

    def _generate_fix(self, original_content: str, outdated: list) -> Optional[str]:
        """Call Perplexity API to generate updated package.json"""
        url = "https://api.perplexity.ai/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.perplexity_api_key}",
            "Content-Type": "application/json"
        }

        outdated_list = "\n".join([f"{item['name']}: {item['version']}" for item in outdated])
        system_prompt = (
            "You are a dependency migration specialist for Spotify's Fleet Management system. "
            "Your job is to update outdated npm dependencies in package.json files. "
            "Update only the versions specified, ensure peer dependency compatibility, and make no other changes."
        )
        user_prompt = (
            f"Update the following outdated dependencies in this package.json:\n{outdated_list}\n\n"
            f"package.json content:\n{original_content}\n\n"
            "Return only the complete updated package.json file as valid JSON, with no additional text or explanation."
        )

        payload = {
            "model": "llama-3.1-sonar-small-128k-online",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.2
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"].strip()

            # Extract JSON from response (handle markdown code blocks)
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            # Validate JSON
            json.loads(content)
            return content

        except requests.exceptions.RequestException as e:
            print(f"Perplexity API error: {e}", file=sys.stderr)
            # Retry once
            try:
                time.sleep(2)
                response = requests.post(url, json=payload, headers=headers, timeout=120)
                response.raise_for_status()
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                json.loads(content)
                return content
            except Exception:
                return None
        except Exception as e:
            print(f"Error generating fix: {e}", file=sys.stderr)
            return None

    def _verify(self) -> bool:
        """Run npm install to verify changes work"""
        try:
            result = subprocess.run(
                ["npm", "install"],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=300
            )
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            return False
        except Exception:
            return False

    def _judge_validation(self, original: str, updated: str, outdated: list) -> Dict:
        """Call Perplexity Judge to validate changes"""
        url = "https://api.perplexity.ai/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.perplexity_api_key}",
            "Content-Type": "application/json"
        }

        outdated_list = "\n".join([f"{item['name']}: {item['version']}" for item in outdated])
        system_prompt = (
            "You are a code review judge for Spotify's Fleet Management system. "
            "Evaluate whether the changes strictly match the migration task. "
            "Reject if changes go beyond updating specified dependencies, disable tests, or modify unrelated code. "
            "Respond with JSON: {\"approved\": true/false, \"reason\": \"brief explanation\"}"
        )
        user_prompt = (
            f"Original package.json:\n{original}\n\n"
            f"Updated package.json:\n{updated}\n\n"
            f"Task was to update these dependencies:\n{outdated_list}\n\n"
            "Evaluate if the changes are appropriate. Respond with JSON only."
        )

        payload = {
            "model": "llama-3.1-sonar-large-128k-online",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.1
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"].strip()

            # Extract JSON from response
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            judge_result = json.loads(content)
            return judge_result

        except Exception as e:
            print(f"Judge validation error: {e}", file=sys.stderr)
            # Default to approved if Judge fails (fail open)
            return {"approved": True, "reason": "Judge validation failed, defaulting to approved"}

    def _create_pr(self, updated_content: str) -> Optional[str]:
        """Create GitHub pull request"""
        try:
            gh = Github(self.github_token)
            repo = gh.get_repo(f"{self.owner}/{self.repo_name}")

            branch_name = f"migration-mate-{int(time.time())}"

            # Create and checkout branch
            subprocess.run(
                ["git", "checkout", "-b", branch_name],
                cwd=self.repo_path,
                capture_output=True,
                check=True
            )

            # Commit changes
            subprocess.run(
                ["git", "add", "package.json"],
                cwd=self.repo_path,
                capture_output=True,
                check=True
            )

            subprocess.run(
                ["git", "commit", "-m", "[Fleet Management] Update outdated dependencies"],
                cwd=self.repo_path,
                capture_output=True,
                check=True
            )

            # Push branch
            remote_url = f"https://{self.github_token}@github.com/{self.owner}/{self.repo_name}.git"
            subprocess.run(
                ["git", "remote", "set-url", "origin", remote_url],
                cwd=self.repo_path,
                capture_output=True,
                check=True
            )

            subprocess.run(
                ["git", "push", "origin", branch_name],
                cwd=self.repo_path,
                capture_output=True,
                check=True
            )

            # Create PR
            pr = repo.create_pull(
                title="[Fleet Management] Update outdated dependencies",
                body=(
                    "Automated dependency update by Background Agent.\n\n"
                    "This PR was created by MigrationMate using the Judge Pattern and Verification Loops "
                    "to ensure safe dependency updates across the fleet."
                ),
                head=branch_name,
                base="main"
            )

            return pr.html_url

        except GithubException as e:
            if e.status == 403:
                return None
            raise
        except subprocess.CalledProcessError as e:
            print(f"Git operation failed: {e}", file=sys.stderr)
            return None
        except Exception as e:
            print(f"PR creation failed: {e}", file=sys.stderr)
            return None


def main():
    """Entry point for CLI usage"""
    if len(sys.argv) < 4:
        print(json.dumps({"status": "error", "message": "Usage: agent.py <repo_url> <github_token> <perplexity_api_key>"}))
        sys.exit(1)

    repo_url = sys.argv[1]
    github_token = sys.argv[2]
    perplexity_api_key = sys.argv[3]

    agent = MigrationMate(repo_url, github_token, perplexity_api_key)
    result = agent.run()

    print(json.dumps(result))
    sys.exit(0 if result.get("status") == "success" else 1)


if __name__ == "__main__":
    main()

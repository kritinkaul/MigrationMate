# MigrationMate

MigrationMate is a Backstage plugin that automates dependency updates across repositories using AI agents. This project implements patterns from Spotify's Background Coding Agent system, including the Judge Pattern and Verification Loops for safe, automated dependency migrations.

## Problem

Manually updating dependencies across many repositories is toil. It's repetitive, error-prone, and takes time away from building features. MigrationMate eliminates this toil by automating dependency updates with AI-powered agents that validate changes before creating pull requests.

## How It Works

MigrationMate uses a three-component architecture:

1. **Python Agent** - The workhorse that clones repos, scans dependencies, generates updates using Perplexity API, verifies changes work, and creates PRs
2. **Backend Plugin** - A Backstage Scaffolder action that executes the Python agent and manages the process
3. **Frontend Plugin** - A React component that appears on service pages, allowing users to trigger migrations with a button click

The system implements two key patterns from Spotify's engineering approach:

### Judge Pattern

After generating dependency updates, a second LLM call (the Judge) validates that changes match the original task and don't go beyond scope. The Judge uses a larger, more capable model (`llama-3.1-sonar-large-128k-online`) with lower temperature for deterministic validation. This prevents the agent from making unrelated changes, disabling tests, or modifying code outside the migration scope.

### Verification Loops

Before creating a PR, the agent runs `npm install` in the cloned repository to verify the updated dependencies actually work. This ensures we don't create PRs that break builds, catching issues before they reach code review.

## Architecture

```
┌─────────────────┐
│  Frontend       │  React component in Backstage catalog
│  (MigrationCard)│  Triggers migration via Scaffolder
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Backend Plugin │  Scaffolder Action executes Python agent
│  (runMigration) │  Passes env vars, logs process
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Python Agent   │  Clones repo, updates deps, verifies,
│  (agent.py)     │  judges, creates PR
└─────────────────┘
```

## Project Structure

```
MigrationMate/
├── app-config.yaml           # Backstage configuration
├── catalog-info.yaml         # Backstage catalog entry
├── package.json              # Root workspace package
├── packages/
│   ├── app/                  # Frontend Backstage app
│   │   └── src/
│   │       ├── App.tsx
│   │       └── components/
│   │           └── catalog/
│   │               └── EntityPage.tsx
│   ├── backend/              # Backend Backstage app
│   │   └── src/
│   │       └── index.ts
│   └── migration-agent/      # Python migration agent
│       ├── agent.py
│       └── requirements.txt
├── plugins/
│   ├── migration-mate/       # Frontend plugin
│   │   └── src/
│   │       ├── plugin.ts
│   │       └── components/
│   │           └── MigrationCard/
│   └── migration-mate-backend/  # Backend plugin
│       └── src/
│           ├── module.ts
│           └── actions/
│               └── runMigration.ts
└── templates/
    └── migration-mate-run/   # Scaffolder template
        └── template.yaml
```

## Setup Instructions

### Prerequisites

- Node.js 18+ and Yarn
- Python 3.11+
- Git
- GitHub Personal Access Token with `repo` scope
- Perplexity API key

### Installation

1. Clone this repository:
   ```bash
   git clone <repository-url>
   cd MigrationMate
   ```

2. Create `.env` file in the root directory:
   ```bash
   cp .env.example .env
   # Edit .env with your actual tokens
   ```
   
   Required environment variables:
   ```
   GITHUB_TOKEN=your_github_personal_access_token
   PERPLEXITY_API_KEY=your_perplexity_api_key
   AGENT_PATH=packages/migration-agent
   ```

3. Install Node.js dependencies:
   ```bash
   yarn install
   ```

4. Install Python dependencies:
   ```bash
   cd packages/migration-agent
   pip install -r requirements.txt
   cd ../..
   ```

5. Start Backstage:
   ```bash
   yarn dev
   ```

The app will be available at `http://localhost:3000` and the backend at `http://localhost:7007`.

### GitHub Personal Access Token

Create a token at https://github.com/settings/tokens with the `repo` scope. This allows the agent to:
- Clone repositories
- Create branches
- Push changes
- Create pull requests

### Testing the Migration

1. Start Backstage with `yarn dev`
2. Navigate to the Catalog at `http://localhost:3000/catalog`
3. Click on a service entity that has a `github.com/project-slug` annotation
4. Look for the "Fleet Management: Dependency Migration" card
5. Click "Run Migration" to start the process
6. Wait for the migration to complete (up to 5 minutes)
7. Check the PR created in your GitHub repository

## Technical Details

### Perplexity API Usage

MigrationMate uses Perplexity's API with two different models:

**Code Generation** (`llama-3.1-sonar-small-128k-online`)
- Temperature: 0.2 (more deterministic)
- Used for generating updated `package.json` files
- Faster and cheaper for straightforward code generation tasks

**Judge Validation** (`llama-3.1-sonar-large-128k-online`)
- Temperature: 0.1 (highly deterministic)
- Used for validating changes match the migration task
- Larger model provides better reasoning for validation decisions

### Dependency Scanning

The agent scans for outdated patterns:
- `^16` - Major version 16 (e.g., `^16.0.0`)
- `^2` - Major version 2 (e.g., `^2.0.0`)
- `~1` - Minor version 1 (e.g., `~1.0.0`)

These patterns indicate dependencies that may have newer versions available.

### GitHub PR Creation

The agent:
1. Creates a new branch: `migration-mate-{timestamp}`
2. Commits the updated `package.json`
3. Pushes the branch to GitHub
4. Creates a PR with title: `[Fleet Management] Update outdated dependencies`

## Error Handling

The system handles several error scenarios:

- **No package.json**: Returns `no_changes` status
- **npm install fails**: Returns `verification_failed` with error message
- **Judge rejects**: Returns `judge_rejected` with reason
- **GitHub API rate limit**: Catches exception and returns error
- **Perplexity API errors**: Retries once, then fails gracefully
- **Clone timeout**: Kills process after 60 seconds

## Key Concepts

### Fleet Management
Managing changes across many repositories systematically.

### Background Agent
An automated agent that runs in the background, performing maintenance tasks.

### Golden Paths
Standardized, well-tested approaches to common tasks.

### Judge Pattern
A second LLM call that validates the first LLM's output.

### Verification Loops
Running actual tests or builds before creating PRs.

## References

This project implements patterns described in Spotify's engineering blog posts about Background Coding Agents (November/December 2025).

## License

Apache-2.0

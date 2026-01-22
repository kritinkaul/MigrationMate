# MigrationMate

A Backstage plugin that automates dependency updates across repositories using AI.

## What It Does

MigrationMate scans repositories for outdated npm dependencies and automatically creates pull requests with updated versions. It uses Perplexity API to generate updates and validates them before creating PRs.

## How to Run

### Prerequisites

- Node.js 18+ and Yarn
- Python 3.11+
- Git
- GitHub Personal Access Token with `repo` scope
- Perplexity API key

### Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/kritinkaul/MigrationMate.git
   cd MigrationMate
   ```

2. Create `.env` file:
   ```bash
   cp .env.example .env
   ```
   
   Add your tokens:
   ```
   GITHUB_TOKEN=your_github_personal_access_token
   PERPLEXITY_API_KEY=your_perplexity_api_key
   AGENT_PATH=packages/migration-agent
   ```

3. Install dependencies:
   ```bash
   yarn install
   cd packages/migration-agent
   pip install -r requirements.txt
   cd ../..
   ```

4. Start Backstage:
   ```bash
   yarn dev
   ```

The app will be available at `http://localhost:3000`.

### Usage

1. Start Backstage with `yarn dev`
2. Go to the Catalog at `http://localhost:3000/catalog`
3. Click on a service entity with a `github.com/project-slug` annotation
4. Find the "Fleet Management: Dependency Migration" card
5. Click "Run Migration"
6. Check the PR created in your GitHub repository

## License

Apache-2.0

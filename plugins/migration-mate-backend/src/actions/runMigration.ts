import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { Config } from '@backstage/config';
import { exec } from 'child_process';
import { promisify } from 'util';
import * as path from 'path';
import * as fs from 'fs';

const execAsync = promisify(exec);

export function createRunMigrationAction(options: { config: Config }) {
  return createTemplateAction({
    id: 'migration-mate:run',
    schema: {
      input: {
        type: 'object',
        required: ['repoUrl'],
        properties: {
          repoUrl: {
            title: 'Repository URL',
            type: 'string',
            description: 'GitHub repository URL to migrate dependencies',
          },
        },
      },
      output: {
        type: 'object',
        properties: {
          status: {
            title: 'Migration Status',
            type: 'string',
          },
          prUrl: {
            title: 'Pull Request URL',
            type: 'string',
          },
        },
      },
    },
    async handler(ctx) {
      const repoUrl = ctx.input.repoUrl as string;

      ctx.logger.info(`Starting migration for repository: ${repoUrl}`);

      const githubToken = process.env.GITHUB_TOKEN;
      const perplexityApiKey = process.env.PERPLEXITY_API_KEY;
      const agentPath = process.env.AGENT_PATH || 'packages/migration-agent';

      if (!githubToken) {
        throw new Error('GITHUB_TOKEN environment variable is not set');
      }
      if (!perplexityApiKey) {
        throw new Error('PERPLEXITY_API_KEY environment variable is not set');
      }

      const agentScriptPath = path.resolve(process.cwd(), agentPath, 'agent.py');
      if (!fs.existsSync(agentScriptPath)) {
        throw new Error(`Agent script not found at ${agentScriptPath}`);
      }

      const pythonCommand = `python3 "${agentScriptPath}" "${repoUrl}" "${githubToken}" "${perplexityApiKey}"`;

      try {
        ctx.logger.info('Executing migration agent');
        const { stdout, stderr } = await execAsync(pythonCommand, {
          timeout: 300000,
          maxBuffer: 10 * 1024 * 1024,
          env: {
            ...process.env,
            GITHUB_TOKEN: githubToken,
            PERPLEXITY_API_KEY: perplexityApiKey,
            AGENT_PATH: agentPath,
          },
        });

        if (stderr) {
          ctx.logger.info(stderr);
        }

        let result;
        try {
          result = JSON.parse(stdout.trim());
        } catch (parseError) {
          ctx.logger.error(`Failed to parse agent output: ${stdout}`);
          throw new Error('Agent returned invalid JSON response');
        }

        ctx.logger.info(`Migration completed with status: ${result.status}`);

        if (result.status === 'success') {
          ctx.output('status', 'success');
          ctx.output('prUrl', result.pr_url);
          ctx.logger.info(`Pull request created: ${result.pr_url}`);
        } else if (result.status === 'no_changes') {
          ctx.output('status', 'no_changes');
          ctx.logger.info('No changes needed - dependencies are up to date');
        } else if (result.status === 'verification_failed') {
          ctx.output('status', 'verification_failed');
          ctx.logger.error(`Verification failed: ${result.error || 'Unknown error'}`);
        } else if (result.status === 'judge_rejected') {
          ctx.output('status', 'judge_rejected');
          ctx.logger.error(`Judge rejected changes: ${result.reason || 'Unknown reason'}`);
        } else {
          ctx.output('status', result.status);
          ctx.logger.error(`Migration failed: ${result.message || 'Unknown error'}`);
        }
      } catch (error: any) {
        if (error.code === 'ETIMEDOUT' || error.signal === 'SIGTERM') {
          ctx.logger.error('Migration agent timed out');
          throw new Error('Migration operation timed out after 5 minutes');
        }
        ctx.logger.error(`Migration failed: ${error.message}`);
        throw error;
      }
    },
  });
}

import React, { useState } from 'react';
import { useEntity } from '@backstage/plugin-catalog-react';
import {
  InfoCard,
  InfoCardVariants,
} from '@backstage/core-components';
import {
  Button,
  Typography,
  Chip,
  Box,
  CircularProgress,
  Link,
  makeStyles,
} from '@material-ui/core';
import { Alert } from '@material-ui/lab';
import { useApi, configApiRef } from '@backstage/core-plugin-api';

const useStyles = makeStyles((theme) => ({
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: theme.spacing(2),
  },
  buttonContainer: {
    display: 'flex',
    alignItems: 'center',
    gap: theme.spacing(1),
  },
}));

export const MigrationCard = () => {
  const classes = useStyles();
  const { entity } = useEntity();
  const configApi = useApi(configApiRef);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{
    status: string;
    prUrl?: string;
    error?: string;
  } | null>(null);

  const githubProjectSlug = entity.metadata.annotations?.['github.com/project-slug'];
  const githubUrl = githubProjectSlug
    ? `https://github.com/${githubProjectSlug}`
    : null;

  if (!githubUrl) {
    return null;
  }

  const handleMigration = async () => {
    setLoading(true);
    setResult(null);

    try {
      const backendUrl = configApi.getString('backend.baseUrl');
      
      const response = await fetch(`${backendUrl}/api/scaffolder/v2/tasks`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          templateRef: 'template:default/migration-mate-run',
          values: {
            repoUrl: githubUrl,
          },
        }),
      });

      if (!response.ok) {
        throw new Error(`Failed to start migration: ${response.statusText}`);
      }

      const taskData = await response.json();
      const taskId = taskData.id;

      // Poll for task completion
      let attempts = 0;
      const maxAttempts = 60;

      while (attempts < maxAttempts) {
        await new Promise(resolve => setTimeout(resolve, 5000));
        
        const statusResponse = await fetch(`${backendUrl}/api/scaffolder/v2/tasks/${taskId}`);
        if (!statusResponse.ok) {
          throw new Error('Failed to check task status');
        }
        
        const statusData = await statusResponse.json();
        
        if (statusData.status === 'completed') {
          const prUrl = statusData.output?.links?.[0]?.url;
          setResult({
            status: 'success',
            prUrl: prUrl || undefined,
          });
          return;
        } else if (statusData.status === 'failed') {
          setResult({
            status: 'error',
            error: 'Migration task failed - check Backstage logs for details',
          });
          return;
        }
        
        attempts++;
      }

      setResult({
        status: 'error',
        error: 'Migration task timed out',
      });
    } catch (error: any) {
      setResult({
        status: 'error',
        error: error.message || 'Failed to start migration',
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <InfoCard
      title="Fleet Management: Dependency Migration"
      variant={InfoCardVariants.gridItem}
    >
      <Box className={classes.container}>
        <Typography variant="body2" color="textSecondary">
          Automatically update outdated dependencies using Background Agent with
          Judge Pattern validation and verification loops.
        </Typography>

        <Typography variant="caption" color="textSecondary">
          Repository: {githubUrl}
        </Typography>

        {result && result.status === 'success' && (
          <Alert severity="success">
            <Typography variant="body2">
              Migration completed successfully.
              {result.prUrl && (
                <>
                  {' '}Pull request created:{' '}
                  <Link href={result.prUrl} target="_blank" rel="noopener">
                    View PR
                  </Link>
                </>
              )}
            </Typography>
          </Alert>
        )}

        {result && result.status === 'no_changes' && (
          <Alert severity="info">
            <Typography variant="body2">
              No changes needed - dependencies are up to date
            </Typography>
          </Alert>
        )}

        {result && result.status !== 'success' && result.status !== 'no_changes' && (
          <Alert severity="error">
            <Typography variant="body2">
              {result.error || 'Migration failed'}
            </Typography>
          </Alert>
        )}

        <Box className={classes.buttonContainer}>
          <Button
            variant="contained"
            color="primary"
            onClick={handleMigration}
            disabled={loading}
            startIcon={loading ? <CircularProgress size={16} /> : null}
          >
            {loading ? 'Running Migration...' : 'Run Migration'}
          </Button>

          {result && result.status === 'success' && (
            <Chip label="Completed" color="primary" size="small" />
          )}
        </Box>
      </Box>
    </InfoCard>
  );
};

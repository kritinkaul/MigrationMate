import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { coreServices } from '@backstage/backend-plugin-api';
import { createRunMigrationAction } from './actions/runMigration';

export const scaffolderModuleMigrationMate = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'migration-mate',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        scaffolder.addActions(createRunMigrationAction({ config }));
      },
    });
  },
});

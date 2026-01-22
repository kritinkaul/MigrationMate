import { createPlugin, createComponentExtension } from '@backstage/core-plugin-api';

export const migrationMatePlugin = createPlugin({
  id: 'migration-mate',
});

export const EntityMigrationCard = migrationMatePlugin.provide(
  createComponentExtension({
    name: 'EntityMigrationCard',
    component: {
      lazy: () =>
        import('./components/MigrationCard/MigrationCard').then(
          m => m.MigrationCard,
        ),
    },
  }),
);

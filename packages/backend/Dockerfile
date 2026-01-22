FROM node:18-bookworm-slim

WORKDIR /app

COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile

COPY . .

CMD ["node", "packages/backend", "--config", "app-config.yaml"]

FROM node:24-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm install --include=dev --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev
ENV NODE_ENV=production
ENV PORT=7860
EXPOSE 7860
USER node
CMD ["node", "server.ts"]

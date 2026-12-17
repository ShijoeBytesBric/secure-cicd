FROM node:22-alpine

WORKDIR /app
COPY services/web/package.json ./package.json
COPY services/web/server.js ./server.js

USER node
EXPOSE 3000
CMD ["node", "server.js"]

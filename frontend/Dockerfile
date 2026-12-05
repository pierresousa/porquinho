# Frontend para rodar fora da Vercel (ex.: no seu computador, com docker-compose.server.yml).
# A Vercel não usa este arquivo.
FROM node:22-alpine

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

# O repositório não versiona o package-lock.json: instala pelo package.json.
COPY package.json ./
RUN npm install --no-audit --no-fund

COPY . .

# O endereço da API e o endereço público entram no build (o Next grava os redirecionamentos de /api/*).
ARG API_INTERNAL_URL=http://api:8000
ARG NEXT_PUBLIC_SITE_URL=http://localhost:3000
ARG NEXT_PUBLIC_CONTROLLER_NAME=
ARG NEXT_PUBLIC_CONTACT_EMAIL=
ENV API_INTERNAL_URL=$API_INTERNAL_URL \
    NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL \
    NEXT_PUBLIC_CONTROLLER_NAME=$NEXT_PUBLIC_CONTROLLER_NAME \
    NEXT_PUBLIC_CONTACT_EMAIL=$NEXT_PUBLIC_CONTACT_EMAIL
RUN npm run build && chown -R node:node /app/.next

ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["node", "node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]

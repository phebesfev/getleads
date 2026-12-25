FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Railway injects VITE_API_BASE as a build-time env var.
ARG VITE_API_BASE=
ENV VITE_API_BASE=${VITE_API_BASE}
RUN echo "VITE_API_BASE=${VITE_API_BASE}" && npm run build

FROM node:22-alpine
WORKDIR /app
RUN npm install -g serve@14
COPY --from=build /app/dist ./dist
ENV PORT=3000
EXPOSE 3000
CMD ["sh", "-c", "serve -s dist -l tcp://0.0.0.0:$PORT"]

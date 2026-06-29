### Dockerfile for Nginx + Frontend build
# Multi-stage build: build React/Vite app, then serve with Nginx

FROM node:20-alpine AS frontend-builder

WORKDIR /frontend

# Install dependencies
COPY frontend/package.json ./
# Use npm install (works with or without package-lock.json)
# For production, consider generating package-lock.json first with: npm install
RUN npm install

# Copy source and build
COPY frontend/ ./

# Use relative API URL so frontend and API share origin via Nginx
ARG VITE_API_URL=/api
ENV VITE_API_URL=${VITE_API_URL}

RUN npm run build


FROM nginx:alpine

WORKDIR /usr/share/nginx/html

# Copy Nginx config
COPY nginx/nginx.conf /etc/nginx/nginx.conf

# Copy built frontend assets
COPY --from=frontend-builder /frontend/dist/ ./

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]


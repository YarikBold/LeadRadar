FROM node:24-alpine AS build
RUN --mount=type=bind,source=apps/web,target=/source \
    --mount=type=bind,source=infra/nginx/default.conf,target=/nginx.conf \
    mkdir -p /build /release/etc/nginx/conf.d /release/usr/share/nginx/html \
    && cp -R /source/. /build/ \
    && cd /build \
    && npm ci --no-audit --no-fund \
    && npm run build \
    && cp -R dist/. /release/usr/share/nginx/html/ \
    && cp /nginx.conf /release/etc/nginx/conf.d/default.conf \
    && chmod -R a+rX /release \
    && rm -rf /build /root/.npm

FROM nginx:alpine
COPY --from=build /release/ /
EXPOSE 8080

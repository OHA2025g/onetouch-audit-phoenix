FROM node:20-alpine AS build

WORKDIR /app

COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile

ARG REACT_APP_BACKEND_URL=http://localhost:5180
ARG REACT_APP_DEMO_MODE=1
ENV REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL
ENV REACT_APP_DEMO_MODE=$REACT_APP_DEMO_MODE
ENV NODE_ENV=production

COPY . .
RUN yarn build

FROM nginx:1.27-alpine

RUN apk add --no-cache openssl

COPY nginx.http.conf /etc/nginx/nginx.http.conf
COPY nginx.tls.conf /etc/nginx/nginx.tls.conf
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 80 443

ENTRYPOINT ["/docker-entrypoint.sh"]

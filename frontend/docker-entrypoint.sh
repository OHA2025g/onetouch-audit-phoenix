#!/bin/sh
set -eu

if [ "${OTA_EDGE_TLS:-1}" = "1" ]; then
  mkdir -p /etc/nginx/tls
  if [ ! -f /etc/nginx/tls/cert.pem ] || [ ! -f /etc/nginx/tls/key.pem ]; then
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 \
      -sha256 -days 825 -nodes \
      -keyout /etc/nginx/tls/key.pem \
      -out /etc/nginx/tls/cert.pem \
      -subj "/CN=localhost" \
      -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
    chmod 600 /etc/nginx/tls/key.pem
  fi
  cp /etc/nginx/nginx.tls.conf /etc/nginx/conf.d/default.conf
else
  cp /etc/nginx/nginx.http.conf /etc/nginx/conf.d/default.conf
fi

exec nginx -g "daemon off;"

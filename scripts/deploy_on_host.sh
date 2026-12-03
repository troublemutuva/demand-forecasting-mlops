#!/usr/bin/env bash
# Runs ON the EC2 instance (invoked via SSM). Requires: IMAGE, AWS_REGION.
set -euo pipefail
: "${IMAGE:?IMAGE not set}" "${AWS_REGION:?AWS_REGION not set}"

REGISTRY="${IMAGE%%/*}"
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"

export IMAGE
docker compose -f docker-compose.prod.yml up -d --pull always --remove-orphans

echo "Waiting for API health..."
for i in $(seq 1 30); do
  if curl -sf http://localhost:8000/health; then echo; echo "Deployed $IMAGE"; exit 0; fi
  sleep 2
done
echo "API failed health check" >&2
docker compose -f docker-compose.prod.yml logs api --tail 50 >&2
exit 1

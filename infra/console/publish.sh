#!/usr/bin/env bash
# Build the page and upload it: hashed files first, index.html last, so a visitor never gets a page
# whose files are not there yet.
#
#   AWS_PROFILE=agentic TF=<terraform> bash infra/console/publish.sh
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash on Windows would turn "/index.html" into a disk path
cd "$(dirname "$0")"
TF=${TF:-terraform}
REGION=${AWS_REGION:-ap-south-1}
BUCKET=$("$TF" output -raw site_bucket)
DISTRIBUTION=$("$TF" output -raw distribution_id)

(cd ../../web && npm ci --no-audit --no-fund && npm run build)
cd ../../web/dist
aws s3 sync assets "s3://$BUCKET/assets" --region "$REGION" --cache-control "public, max-age=31536000, immutable"
aws s3 sync . "s3://$BUCKET" --region "$REGION" --exclude "assets/*" --exclude index.html --cache-control "public, max-age=300"
aws s3 cp index.html "s3://$BUCKET/index.html" --region "$REGION" --cache-control "no-cache"
aws cloudfront create-invalidation --distribution-id "$DISTRIBUTION" --paths "/index.html" "/data/*" --query Invalidation.Id --output text
